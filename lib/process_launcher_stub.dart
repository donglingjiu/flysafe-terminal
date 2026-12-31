// Web 端: 桌面进程能力不可用, UI 回落为"复制命令 + 手动启动"
class ProcSlot {
  final String label;
  bool running = false;
  final List<String> tail = [];
  ProcSlot(this.label);
}

Future<String?> procStart(String label, List<String> cmd, {String? cwd}) async =>
    'desktop-only'; // web 端不该被调用(UI 按 kIsWeb 分流)
Future<void> procStop(String label) async {}
List<ProcSlot> procSlots() => [];
