import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'process_launcher.dart';

void main() => runApp(const FlysafeApp());

// ================= 数据模型 =================

class Inventory {
  final String scannedAt;
  final List<Device> devices;
  Inventory(this.scannedAt, this.devices);

  static Future<Inventory> load() async {
    final s = await rootBundle.loadString('assets/inventory.json');
    final m = jsonDecode(s) as Map<String, dynamic>;
    final devs = ((m['devices'] ?? const []) as List)
        .map((e) => Device.fromJson((e as Map).cast<String, dynamic>()))
        .toList();
    return Inventory((m['scanned_at'] ?? '') as String, devs);
  }
}

class Device {
  final String source, name, type, addr, diagnosable, adapterHint;
  final int port;
  final int? rssi;
  final Map<String, String> txt;

  Device.fromJson(Map<String, dynamic> j)
      : source = j['source'] as String? ?? '',
        name = j['name'] as String? ?? '(unknown)',
        type = j['type'] as String? ?? '',
        addr = j['addr'] as String? ?? '',
        port = (j['port'] as num?)?.toInt() ?? 0,
        rssi = (j['rssi'] as num?)?.toInt(),
        diagnosable = j['diagnosable'] as String? ?? '',
        adapterHint = j['adapter_hint'] as String? ?? '',
        txt = ((j['txt'] ?? const {}) as Map)
            .map((k, v) => MapEntry(k.toString(), v.toString()))
            ..removeWhere((k, v) => k.isEmpty || v == 'null');

  bool get isBle => source == 'ble';
  bool get isProbable => diagnosable == 'probable';
  bool get isAnonymous => isBle && (name.isEmpty || name == '(unknown)');
  String get shortType => type.contains('._') ? type.split('.').first : type;
}

// ================= App 入口 =================

class FlysafeApp extends StatelessWidget {
  const FlysafeApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'FLYSAFE',
        theme: ThemeData(primarySwatch: Colors.indigo),
        home: const DeviceListPage(),
      );
}

// ================= 页面一: 设备列表 =================

class DeviceListPage extends StatefulWidget {
  const DeviceListPage({super.key});
  @override
  State<DeviceListPage> createState() => _DeviceListPageState();
}

class _DeviceListPageState extends State<DeviceListPage> {
  late Future<Inventory> _future;

  @override
  void initState() {
    super.initState();
    _future = Inventory.load();
  }

  int _cmp(Device a, Device b) {
    final r = (a.isProbable ? 0 : 1).compareTo(b.isProbable ? 0 : 1);
    if (r != 0) return r;
    return a.name.toLowerCase().compareTo(b.name.toLowerCase());
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('FLYSAFE 设备'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: '重新加载档案',
            onPressed: () => setState(() => _future = Inventory.load()),
          ),
        ],
      ),
      body: FutureBuilder<Inventory>(
        future: _future,
        builder: (c, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(
                  '档案加载失败: ${snap.error}\n\n'
                  '请先运行 device_discovery.py, 并把 docs/validation/inventory.json\n'
                  '拷贝到 assets/ 后重新 flutter build web',
                  textAlign: TextAlign.center,
                ),
              ),
            );
          }
          final inv = snap.data!;
          final mdns = inv.devices.where((d) => !d.isBle).toList()..sort(_cmp);
          final ble = inv.devices.where((d) => d.isBle && !d.isAnonymous).toList()..sort(_cmp);
          final anon = inv.devices.where((d) => d.isAnonymous).length;
          final probable = inv.devices.where((d) => d.isProbable).length;
          return ListView(
            padding: const EdgeInsets.all(8),
            children: [
              Card(
                child: ListTile(
                  leading: const Icon(Icons.inventory),
                  title: Text('设备档案  @ ${inv.scannedAt}'),
                  subtitle: Text('mDNS ${mdns.length} 台 / 有名BLE ${ble.length} 台 / '
                      '匿名BLE $anon 台, 可诊断 probable $probable 台'),
                ),
              ),
              const Padding(
                padding: EdgeInsets.fromLTRB(12, 10, 8, 2),
                child: Text('局域网设备 (mDNS)',
                    style: TextStyle(fontWeight: FontWeight.bold)),
              ),
              ...mdns.map((d) => _tile(context, d)),
              const Padding(
                padding: EdgeInsets.fromLTRB(12, 12, 8, 2),
                child: Text('蓝牙设备 (BLE, 有名)',
                    style: TextStyle(fontWeight: FontWeight.bold)),
              ),
              ...ble.map((d) => _tile(context, d)),
              if (anon > 0)
                ListTile(
                  leading: const Icon(Icons.blur_on),
                  title: Text('$anon 台匿名 BLE 设备 (无名称广播)'),
                  subtitle: const Text('全量数据保留在 JSON 档案中, 列表默认折叠'),
                ),
            ],
          );
        },
      ),
    );
  }

  Widget _tile(BuildContext ctx, Device d) {
    final star = d.isProbable;
    return Card(
      child: ListTile(
        leading: Icon(d.isBle ? Icons.bluetooth : Icons.lan,
            color: star ? Colors.indigo : Colors.grey),
        title: Row(children: [
          Expanded(
              child: Text(d.name,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                      fontWeight: star ? FontWeight.bold : FontWeight.normal))),
          if (star)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                  color: Colors.indigo.shade50,
                  borderRadius: BorderRadius.circular(10)),
              child: Text('★${d.adapterHint}',
                  style: const TextStyle(fontSize: 11, color: Colors.indigo)),
            ),
        ]),
        subtitle: d.isBle
            ? Text('${d.addr}   rssi=${d.rssi}')
            : Text('${d.shortType}   ${d.addr}:${d.port}'),
        onTap: () => Navigator.push(ctx,
            MaterialPageRoute(builder: (_) => DeviceDetailPage(device: d))),
      ),
    );
  }
}

// ================= 页面二: 设备详情 =================

Future<void> _autoLaunch(Device device) async {
  final adapter = device.adapterHint ?? 'udpjson';
  final err = await procStart('engine', [
    'python', '-u', 'agent/diagnosis_engine.py', '--adapter', adapter, '--ws', '5678',
  ]);
  if (err != null) debugPrint('[LAUNCH] engine: ' + err);
  if ((device.txt['board'] ?? '') == 'mock') {
    await procStart('mock', [
      'python', 'agent/mock_mqtt_device.py', '--schedule',
      'normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10',
    ]);
  }
}

class DeviceDetailPage extends StatelessWidget {
  final Device device;
  const DeviceDetailPage({super.key, required this.device});

  String get _cmdHint {
    if (device.adapterHint == 'udpjson') {
      return 'python -u agent/diagnosis_engine.py --adapter udpjson --ws 5678\n'
          'python agent/mock_mqtt_device.py --schedule '
          '"normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10"';
    }
    if (device.adapterHint == 'mqtt') {
      return '(M2.3+) ESPHome 设备经 MQTT 接入, 敬请期待';
    }
    return '(仅档案记录, 暂无直接接入方案)';
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(device.name)),
        body: ListView(padding: const EdgeInsets.all(12), children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(device.isBle ? '蓝牙设备' : '局域网设备',
                        style: const TextStyle(color: Colors.grey, fontSize: 12)),
                    const SizedBox(height: 4),
                    Text(device.isBle ? device.addr : '${device.addr}:${device.port}',
                        style: const TextStyle(
                            fontSize: 16, fontWeight: FontWeight.bold)),
                    if (!device.isBle) Text(device.shortType),
                    if (device.rssi != null) Text('信号 rssi=${device.rssi}'),
                  ]),
            ),
          ),
          Card(
            color: device.isProbable ? Colors.indigo.shade50 : Colors.grey.shade100,
            child: ListTile(
              leading: Icon(device.isProbable ? Icons.stars : Icons.inventory_2,
                  color: device.isProbable ? Colors.indigo : Colors.grey),
              title: Text(device.isProbable ? '可诊断 probable' : '仅档案'),
              subtitle: Text(device.isProbable
                  ? '建议接入方式: ${device.adapterHint}'
                  : '未识别为可诊断设备'),
            ),
          ),
          if (device.txt.isNotEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('软硬件信息 (TXT)',
                          style: TextStyle(fontWeight: FontWeight.bold)),
                      const SizedBox(height: 6),
                      ...device.txt.entries.map((e) => Row(children: [
                            Text('${e.key}:  ',
                                style: const TextStyle(color: Colors.grey)),
                            Expanded(child: Text(e.value)),
                          ])),
                    ]),
              ),
            ),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('启动命令',
                        style: TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 6),
                    SelectableText(_cmdHint,
                        style: const TextStyle(
                            fontFamily: 'monospace', fontSize: 12)),
                  ]),
            ),
          ),
          if (device.isProbable)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: ElevatedButton.icon(
                icon: const Icon(Icons.monitor_heart),
                label: Text(device.adapterHint == 'mqtt'
                    ? '进入诊断仪表盘 (mqtt 接入 M2.3+ 敬请期待)'
                    : '进入诊断仪表盘'),
                onPressed: device.adapterHint == 'mqtt'
                    ? null
                    : () async {
                  if (!kIsWeb) { _autoLaunch(device); }
                  Navigator.push(
                    context,
                    MaterialPageRoute(
                        builder: (_) => TelemetryDashboardPage(
                            deviceName: device.name,
                            adapterHint: device.adapterHint))),
              ),
            ),
        ]),
      );
}

// ================= 页面三: 诊断仪表盘 (M2.1 逻辑整体迁入) =================

class TelemetryDashboardPage extends StatefulWidget {
  final String deviceName;
  final String adapterHint;
  const TelemetryDashboardPage(
      {super.key, this.deviceName = '设备', this.adapterHint = ''});
  @override
  State<TelemetryDashboardPage> createState() =>
      _TelemetryDashboardPageState();
}

class _TelemetryDashboardPageState extends State<TelemetryDashboardPage> {
  WebSocketChannel? _ch;
  Timer? _procTimer;
  Map<String, dynamic>? _snap;
  String _wsState = 'connecting';

  @override
  void initState() {
    super.initState();
    _connect();
    if (!kIsWeb) {
      _procTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
        if (mounted) setState(() {});
      });
    }
  }

  void _connect() {
    _ch?.sink.close();
    setState(() => _wsState = 'connecting');
    try {
      final ch = WebSocketChannel.connect(Uri.parse('ws://127.0.0.1:5678'));
    ch.ready.catchError((_) {});
    Future.delayed(const Duration(seconds: 3), () {
      if (mounted && _wsState != 'open') _connect();
    });
      ch.stream.listen(
        (msg) {
        // ignore: avoid_print
        print('[WS][DBG] ' + (msg is String
            ? 'S[' + msg.substring(0, msg.length.clamp(0, 120)) + ']'
            : 'T=' + msg.runtimeType.toString()));
          try {
            final m = jsonDecode(msg as String) as Map<String, dynamic>;
            if (m['type'] == 'SNAPSHOT') {
              setState(() {
                _snap = m;
                _wsState = 'open';
              });
            }
          } catch (_) {}
        },
        onError: (_) => setState(() => _wsState = 'error'),
        onDone: () => setState(() {
          _wsState = 'closed';
          _snap = null;
        }),
        cancelOnError: false,
      );
      _ch = ch;
    } catch (_) {
      setState(() => _wsState = 'error');
    }
  }

  @override
  void dispose() {
    _ch?.sink.close();
    super.dispose();
  }

  double? _num(v) => v is num ? v.toDouble() : null;

  String _bannerText() {
    final s = _snap;
    if (s == null) return _wsState == 'open' ? '✅ 系统正常' : '等待快照…';
    final faults = (s['faults'] ?? const []) as List;
    if (faults.isEmpty) return '✅ 系统正常';
    final f = (faults.first as Map).cast<String, dynamic>();
    final raw = (f['confidence'] as num?)?.toDouble() ?? 0;
    final conf = raw <= 2.0 ? raw * 100.0 : raw;
    final sym = f['symptoms']?.toString() ?? '';
    final cluster = (f['cluster'] == true && sym.isNotEmpty) ? ' [根因簇: $sym]' : '';
    return 'FAULT: ${f['name']} 置信度 ${conf.toStringAsFixed(1)}%$cluster';
  }

  Color _ageColor(num ms) =>
      ms < 1000 ? Colors.green : (ms < 5000 ? Colors.orange : Colors.red);

  String get _cmdHint {
    if (widget.adapterHint == 'udpjson') {
      return 'python -u agent/diagnosis_engine.py --adapter udpjson --ws 5678\n'
          'python agent/mock_mqtt_device.py --schedule '
          '"normal:10,brownout:10,normal:5,motion_stop:8,comm_loss:8,normal:10"';
    }
    if (widget.adapterHint == 'mqtt') {
      return '(M2.3+) ESPHome 设备经 MQTT 接入, 敬请期待';
    }
    return '(该设备暂无直接接入方案)';
  }

  Widget _led(String label, num? ageMs) {
    final c = ageMs == null ? Colors.grey : _ageColor(ageMs);
    return Column(children: [
      Icon(Icons.circle, color: c, size: 18),
      Text(ageMs == null ? '$label --' : '$label ${ageMs.toStringAsFixed(0)}ms',
          style: const TextStyle(fontSize: 11)),
    ]);
  }

  Widget _statCard(String title, Widget content) => Card(
        child: Padding(
          padding: const EdgeInsets.all(10),
          child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title,
                    style: const TextStyle(fontSize: 12, color: Colors.grey)),
                const SizedBox(height: 4),
                content,
              ]),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final s = _snap;
    double? roll, pitch;
    final att = s?['attitude'];
    if (att is Map) {
      roll = _num(att['roll']);
      pitch = _num(att['pitch']);
    } else if (att is List && att.length >= 2) {
      roll = _num(att[0]);
      pitch = _num(att[1]);
    }
    final mv = _num(s?['voltage_mv']) ?? 0;
    final frac = ((mv - 8500) / 4100).clamp(0.0, 1.0);
    final vColor = mv == 0
        ? Colors.grey
        : (mv < 10500 ? Colors.red : Colors.green);
    final hb = _num(s?['hb_age_ms']);
    final gps = _num(s?['gps_age_ms']);
    final t = _num(s?['t']) ?? 0;
    final faults = ((s?['faults'] ?? const []) as List).isNotEmpty;
    final tail = ((s?['log_tail'] ?? const []) as List).cast<String>();
    final show = tail.length > 12 ? tail.sublist(tail.length - 12) : tail;
    final wsColor = {
      'open': Colors.green,
      'connecting': Colors.orange,
    }[_wsState] ?? Colors.red;

    final banner = Container(
      width: double.infinity,
      color: _snap == null
          ? Colors.grey.shade600
          : (faults ? Colors.red.shade700 : Colors.green.shade600),
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Text(_bannerText(),
          textAlign: TextAlign.center,
          style: const TextStyle(
              color: Colors.white, fontSize: 16, fontWeight: FontWeight.bold)),
    );

    final gauges = Column(children: [
      _statCard(
          '姿态',
          Text(
              roll == null
                  ? '横滚 -°  俯仰 -°'
                  : '横滚 ${roll!.toStringAsFixed(1)}°  俯仰 ${pitch!.toStringAsFixed(1)}°',
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold))),
      _statCard(
          '电池',
          Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(mv > 0 ? '${(mv / 1000).toStringAsFixed(3)} V' : '-- V',
                style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.bold,
                    color: vColor)),
            const SizedBox(height: 6),
            LinearProgressIndicator(value: frac, color: vColor, backgroundColor: Colors.grey.shade300),
          ])),
      _statCard(
          '链路',
          Row(mainAxisAlignment: MainAxisAlignment.spaceAround, children: [
            _led('心跳', hb),
            _led('GPS', gps),
          ])),
    ]);

    final stream = Card(
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(10),
        constraints: const BoxConstraints(minHeight: 200),
        child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('事件流  T+${t.toStringAsFixed(1)}s',
                  style: const TextStyle(fontSize: 12, color: Colors.grey)),
              const SizedBox(height: 6),
              ...show.reversed.map((l) => Text(l,
                  style: const TextStyle(
                      fontFamily: 'monospace', fontSize: 11))),
            ]),
      ),
    );

    return Scaffold(
      appBar: AppBar(
        title: Text('诊断: ${widget.deviceName}'),
        actions: [
          IconButton(
              icon: const Icon(Icons.refresh),
              tooltip: '重连 WS',
              onPressed: _connect),
        ],
      ),
      body: Column(children: [
        banner,
        Padding(
          padding: const EdgeInsets.all(6),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(Icons.circle, color: wsColor, size: 12),
            const SizedBox(width: 6),
            Text('WS $_wsState',
                style: const TextStyle(fontSize: 12, color: Colors.grey)),
            const SizedBox(width: 16),
            Text(widget.adapterHint.isEmpty
                ? ''
                : '若 WS 常红: 终端按提示启动引擎 (${widget.adapterHint})',
                style: const TextStyle(fontSize: 12, color: Colors.grey)),
          ]),
        ),
        if (_wsState != 'open' || _snap == null)
          Card(
            color: Colors.amber.shade50,
            child: Padding(
              padding: const EdgeInsets.all(10),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('引擎未连接 (${widget.adapterHint})',
                        style: const TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 4),
                    SelectableText(_cmdHint,
                        style: const TextStyle(
                            fontFamily: 'monospace', fontSize: 12)),
                  ]),
            ),
          ),
                  if (!kIsWeb)
            ...procSlots().map((s) => Container(
                  margin: const EdgeInsets.only(top: 8),
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                      color: Colors.black87,
                      borderRadius: BorderRadius.circular(8)),
                  child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(children: [
                          Icon(
                              s.running
                                  ? Icons.play_circle
                                  : Icons.stop_circle,
                              size: 16,
                              color: s.running
                                  ? Colors.greenAccent
                                  : Colors.grey),
                          const SizedBox(width: 6),
                          Text(
                              '${s.label}: '
                              '${s.running ? "RUNNING" : "STOPPED"}',
                              style: const TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.bold)),
                          const Spacer(),
                          if (s.running)
                            GestureDetector(
                                onTap: () => procStop(s.label),
                                child: const Text('停止',
                                    style: TextStyle(
                                        fontSize: 12,
                                        color: Colors.redAccent))),
                        ]),
                        const SizedBox(height: 4),
                        Text(
                            s.tail.isEmpty ? '(无输出)' : s.tail.join('
'),
                            style: const TextStyle(
                                fontFamily: 'monospace',
                                fontSize: 10,
                                color: Colors.white70)),
                      ]),
                )),
Expanded(
        child: LayoutBuilder(builder: (c, box) {
            final wide = box.maxWidth > 700;
            return ListView(
              padding: const EdgeInsets.all(8),
              children: wide
                  ? [Row(crossAxisAlignment: CrossAxisAlignment.start,
                      children: [Expanded(child: gauges),
                        Expanded(flex: 2, child: stream)])]
                  : [gauges, stream],
            );
          }),
        ),
      ]),
    );
  }
}
