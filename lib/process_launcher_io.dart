import 'dart:convert';
import 'dart:io';

class ProcSlot {
  final String label;
  bool running = false;
  final List<String> tail = []; // 最近 12 行输出
  Process? _p;
  ProcSlot(this.label);
}

final Map<String, ProcSlot> _slots = {};

List<ProcSlot> procSlots() => _slots.values.toList();

ProcSlot _slot(String label) => _slots.putIfAbsent(label, () => ProcSlot(label));

Future<String?> procStart(String label, List<String> cmd, {String? cwd}) async {
  final s = _slot(label);
  if (s.running) return null; // 防重复拉起
  try {
    final p = await Process.start(cmd.first, cmd.sublist(1),
        workingDirectory: cwd ?? Directory.current.path, // flutter run 时=项目根
        mode: ProcessStartMode.normal);
    s._p = p;
    s.running = true;
    s.tail.clear();
    p.stdout
        .transform(systemEncoding.decoder) // Windows=GBK, python 中文不乱码
        .transform(const LineSplitter())
        .listen((l) {
      s.tail.add(l.trim());
      if (s.tail.length > 12) s.tail.removeAt(0);
    });
    p.stderr
        .transform(systemEncoding.decoder)
        .transform(const LineSplitter())
        .listen((l) {
      s.tail.add('[ERR] ${l.trim()}');
      if (s.tail.length > 12) s.tail.removeAt(0);
    });
    p.exitCode.then((_) => s.running = false);
    return null;
  } catch (e) {
    return e.toString();
  }
}

Future<void> procStop(String label) async {
  final s = _slot(label);
  if (!s.running || s._p == null) return;
  s._p!.kill();
  s.running = false;
}
