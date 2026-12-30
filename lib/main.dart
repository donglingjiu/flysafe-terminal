import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

void main() => runApp(const FlysafeApp());

class Telemetry {
  final double t;
  final int? hbAgeMs;
  final int? gpsAgeMs;
  final int? voltageMv;
  final double rollDeg;
  final double pitchDeg;
  final double conf;
  final String? fault;
  final List<String> symptoms;
  final List<String> logTail;
  Telemetry.fromJson(Map<String, dynamic> j)
      : t = (j['t'] as num?)?.toDouble() ?? 0,
        hbAgeMs = j['hb_age_ms'] as int?,
        gpsAgeMs = j['gps_age_ms'] as int?,
        voltageMv = j['voltage_mv'] as int?,
        rollDeg = (j['roll_deg'] as num?)?.toDouble() ?? 0,
        pitchDeg = (j['pitch_deg'] as num?)?.toDouble() ?? 0,
        conf = (j['conf'] as num?)?.toDouble() ?? 0,
        fault = j['fault'] as String?,
        symptoms = List<String>.from(j['symptoms'] ?? []),
        logTail = List<String>.from(j['log_tail'] ?? []);
}

class FlysafeApp extends StatelessWidget {
  const FlysafeApp({super.key});
  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Flysafe 仪表盘',
      theme: ThemeData.dark(useMaterial3: true),
      home: const DashboardPage(),
    );
  }
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key});
  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  WebSocketChannel? _ch;
  Telemetry? _t;
  bool _wsOk = false;
  Timer? _retry;

  @override
  void initState() {
    super.initState();
    _connect();
  }

  void _connect() {
    try {
      final ch = WebSocketChannel.connect(Uri.parse('ws://127.0.0.1:5678'));
      ch.stream.listen(
        (data) {
          if (!mounted) return;
          setState(() {
            _t = Telemetry.fromJson(jsonDecode(data as String) as Map<String, dynamic>);
            _wsOk = true;
          });
        },
        onError: (Object e) => _down(),
        onDone: _down,
      );
      setState(() => _ch = ch);
    } catch (_) {
      _down();
    }
  }

  void _down() {
    if (!mounted) return;
    setState(() => _wsOk = false);
    _retry?.cancel();
    _retry = Timer(const Duration(seconds: 2), _connect);
  }

  @override
  void dispose() {
    _ch?.sink.close();
    _retry?.cancel();
    super.dispose();
  }

  Color _age(int? ms, int threshold) {
    if (ms == null) return Colors.grey;
    return ms > threshold ? Colors.red : Colors.green;
  }

  @override
  Widget build(BuildContext context) {
    final t = _t;
    return Scaffold(
      backgroundColor: const Color(0xFF0d1117),
      appBar: AppBar(
        backgroundColor: const Color(0xFF161b22),
        title: const Text('FLYSAFE 遥测仪表盘',
            style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 2)),
        actions: [
          _lamp('WS', _wsOk ? Colors.green : Colors.red),
          const SizedBox(width: 8),
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: Center(child: Text('T+${t?.t ?? 0}s')),
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          children: [
            _faultBanner(t),
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(child: _attitudeCard(t)),
                const SizedBox(width: 12),
                Expanded(child: _voltageCard(t)),
                const SizedBox(width: 12),
                Expanded(child: _linkCard(t)),
              ],
            ),
            const SizedBox(height: 12),
            Expanded(child: _eventLog(t)),
          ],
        ),
      ),
    );
  }

  Widget _faultBanner(Telemetry? t) {
    final f = t?.fault;
    if (f == null) {
      return Container(
        height: 44,
        alignment: Alignment.center,
        decoration: BoxDecoration(
            color: Colors.green.shade900, borderRadius: BorderRadius.circular(8)),
        child: const Text('✅ 系统正常',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
      );
    }
    final sym = (t?.symptoms.isNotEmpty ?? false)
        ? '  [根因簇: ${t!.symptoms.join(",")}]'
        : '';
    return Container(
      height: 44,
      alignment: Alignment.center,
      decoration: BoxDecoration(
          color: Colors.red.shade900, borderRadius: BorderRadius.circular(8)),
      child: Text(
          '⚠️ FAULT: $f   置信度 ${(100 * (t?.conf ?? 0)).toStringAsFixed(1)}%$sym',
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
    );
  }

  Widget _card(String title, Widget body) {
    return Card(
      color: const Color(0xFF161b22),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: const TextStyle(color: Colors.blueGrey, fontSize: 12)),
            const SizedBox(height: 8),
            body,
          ],
        ),
      ),
    );
  }

  Widget _attitudeCard(Telemetry? t) {
    return _card('姿态 ATTITUDE', Column(children: [
      _row('横滚', '${t?.rollDeg.toStringAsFixed(1) ?? "--"}°', _bar(t?.rollDeg ?? 0)),
      const SizedBox(height: 6),
      _row('俯仰', '${t?.pitchDeg.toStringAsFixed(1) ?? "--"}°', _bar(t?.pitchDeg ?? 0)),
    ]));
  }

  Widget _bar(double v) {
    return LinearProgressIndicator(
        value: (v.abs() / 60).clamp(0.0, 1.0),
        color: v.abs() > 45 ? Colors.red : Colors.amber,
        backgroundColor: Colors.white24);
  }

  Widget _voltageCard(Telemetry? t) {
    final v = t?.voltageMv;
    final c = v == null
        ? Colors.grey
        : (v < 9500 ? Colors.red : (v < 10500 ? Colors.orange : Colors.green));
    final frac = v == null ? 0.0 : ((v - 9000) / 3600).clamp(0.0, 1.0);
    return _card('电池 SYS_STATUS', Column(children: [
      Text(v == null ? '--' : '${v / 1000} V',
          style: TextStyle(fontSize: 30, fontWeight: FontWeight.bold, color: c)),
      const SizedBox(height: 8),
      LinearProgressIndicator(value: frac, color: c, backgroundColor: Colors.white24),
    ]));
  }

  Widget _linkCard(Telemetry? t) {
    return _card('链路 LINK', Column(children: [
      _rowLamp('心跳', _age(t?.hbAgeMs, 5000), '龄 ${t?.hbAgeMs ?? "--"} ms'),
      const SizedBox(height: 8),
      _rowLamp('GPS', _age(t?.gpsAgeMs, 3000), '龄 ${t?.gpsAgeMs ?? "--"} ms'),
    ]));
  }

  Widget _eventLog(Telemetry? t) {
    final lines = t?.logTail ?? <String>[];
    return _card('事件流(引擎视角)',
        Expanded(
            child: ListView.builder(
                itemCount: lines.length,
                itemBuilder: (BuildContext _, int i) {
                  return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 2),
                      child: Text(lines[i],
                          style: const TextStyle(
                              fontFamily: 'monospace',
                              fontSize: 11,
                              color: Colors.tealAccent)));
                })));
  }

  Widget _row(String k, String v, Widget bar) {
    return Column(children: [
      Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
        Text(k),
        Text(v, style: const TextStyle(fontWeight: FontWeight.bold)),
      ]),
      const SizedBox(height: 4),
      bar,
    ]);
  }

  Widget _rowLamp(String k, Color c, String info) {
    return Row(children: [
      Container(width: 14, height: 14, decoration: BoxDecoration(color: c, shape: BoxShape.circle)),
      const SizedBox(width: 8),
      Text(k, style: const TextStyle(fontSize: 16)),
      const Spacer(),
      Text(info, style: const TextStyle(color: Colors.blueGrey, fontSize: 12)),
    ]);
  }

  Widget _lamp(String k, Color c) {
    return Row(children: [
      const SizedBox(width: 8),
      Container(width: 10, height: 10, decoration: BoxDecoration(color: c, shape: BoxShape.circle)),
      const SizedBox(width: 4),
      Text(k, style: const TextStyle(fontSize: 13)),
    ]);
  }
}
