// MAVLink Flutter 集成基础（UDP 遥测接收 + 命令发送占位）
import 'dart:io';
import 'dart:typed_data';

class MavlinkManager {
  late RawDatagramSocket _socket;
  final String _host = '127.0.0.1';
  final int _port = 14540;

  Future<void> connect() async {
    _socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, _port);
    print('MAVLink UDP bound on $_host:$_port');

    _socket.listen((RawSocketEvent event) {
      if (event == RawSocketEvent.read) {
        final datagram = _socket.receive();
        if (datagram != null) {
          _handleMavlinkMessage(datagram.data);
        }
      }
    });
  }

  void _handleMavlinkMessage(Uint8List data) {
    // TODO: 接入 mavlink_dart 库解析 HEARTBEAT / ATTITUDE / GLOBAL_POSITION_INT
    print('MAVLink packet: ${data.length} bytes');
  }

  void sendCommand(int command, List<int> parameters) {
    // TODO: 构造 MAVLink COMMAND_LONG（RTL=20 / LAND=21 / TERMINATION=185）
    print('Send MAVLink command: $command');
  }

  void close() {
    _socket.close();
    print('MAVLink connection closed');
  }
}
