import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:mqtt_client/mqtt_client.dart';
import 'package:mqtt_client/mqtt_server_client.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SlingaFloodApp());
}

class SlingaFloodApp extends StatelessWidget {
  const SlingaFloodApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Slinga Flood EWS',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF0F766E),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
        scaffoldBackgroundColor: const Color(0xFFF3F6F9),
      ),
      home: const FloodDashboardPage(),
    );
  }
}

class WaterSample {
  final DateTime timestamp;
  final double levelCm;
  const WaterSample(this.timestamp, this.levelCm);
}

class FloodDashboardPage extends StatefulWidget {
  const FloodDashboardPage({super.key});

  @override
  State<FloodDashboardPage> createState() => _FloodDashboardPageState();
}

class _FloodDashboardPageState extends State<FloodDashboardPage> {
  // Locked MQTT topics (SPEC_MQTT_AND_PINOUT.md v3)
  static const String _topicPrefix = 'slinga_k5_244/flood';
  static const String _topicStatus = '$_topicPrefix/status';
  static const String _topicTelemetry = '$_topicPrefix/telemetry';
  static const String _topicRisk = '$_topicPrefix/risk';
  static const int _mqttPort = 1883;
  static const String _publicBroker = 'broker.hivemq.com';

  // Locked staleness & alert thresholds
  static const int _telemetryStaleSec = 8;
  static const int _riskStaleSec = 6;
  static const int _alertCooldownSec = 10;

  static const MethodChannel _alertChannel = MethodChannel(
    'id.uinsaizu.k5.slinga_flood_ews/alert',
  );

  // Broker config state
  bool _useLocalBroker = false;
  String _localBrokerIp = '192.168.43.100';
  String _connStateLabel = 'Menghubungkan...';
  bool _isMuted = false;

  MqttServerClient? _client;
  StreamSubscription<List<MqttReceivedMessage<MqttMessage>>>? _mqttSub;
  Timer? _stalenessTimer;

  // Live telemetry state
  String _deviceStatus = 'unknown';
  DateTime? _lastTelemetryAt;
  DateTime? _lastRiskAt;
  DateTime? _lastAlertSoundAt;

  double _waterLevelNow = 0.0;
  double _riseSpeed = 0.0;
  int _rainValue = 4095;
  double _humidity = 75.0;
  int _floatAlert = 0;

  // Edge fallback values from ESP32 telemetry
  double _edgePred30s = 0.0;
  String _edgeRisk = 'LOW';

  // Authoritative Python ML values from risk topic
  double _remotePred30s = 0.0;
  String _remoteRisk = 'LOW';
  String _dtRisk = '--';
  String _riskSource = 'python_ml';

  final List<WaterSample> _history = [];

  String get _activeBroker => _useLocalBroker ? _localBrokerIp : _publicBroker;

  @override
  void initState() {
    super.initState();
    _loadPrefsAndConnect();
    // 1s ticker drives dual staleness banners even when MQTT goes completely silent
    _stalenessTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      _pruneOldHistory();
      setState(() {});
    });
  }

  @override
  void dispose() {
    _stalenessTimer?.cancel();
    _disconnectMqtt();
    super.dispose();
  }

  Future<void> _loadPrefsAndConnect() async {
    final prefs = await SharedPreferences.getInstance();
    setState(() {
      _useLocalBroker = prefs.getBool('use_local_broker') ?? false;
      _localBrokerIp = prefs.getString('local_broker_ip') ?? '192.168.43.100';
    });
    await _connectMqtt();
  }

  Future<void> _saveBrokerPrefs() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool('use_local_broker', _useLocalBroker);
    await prefs.setString('local_broker_ip', _localBrokerIp);
  }

  void _disconnectMqtt() {
    _mqttSub?.cancel();
    _mqttSub = null;
    try {
      _client?.disconnect();
    } catch (_) {}
    _client = null;
  }

  Future<void> _connectMqtt() async {
    _disconnectMqtt();
    if (!mounted) return;
    setState(() {
      _connStateLabel = 'Menghubungkan ke $_activeBroker...';
    });

    final clientId =
        'slinga_k5_app_${DateTime.now().millisecondsSinceEpoch}_${Random().nextInt(999)}';
    final client = MqttServerClient(_activeBroker, clientId)
      ..port = _mqttPort
      ..keepAlivePeriod = 20
      ..connectTimeoutPeriod = 6000
      ..autoReconnect = true
      ..resubscribeOnAutoReconnect = true
      ..logging(on: false);

    client.onConnected = () {
      if (!mounted) return;
      setState(() => _connStateLabel = 'Terhubung ($_activeBroker)');
    };
    client.onDisconnected = () {
      if (!mounted) return;
      setState(() => _connStateLabel = 'Terputus ($_activeBroker)');
    };
    client.onAutoReconnect = () {
      if (!mounted) return;
      setState(() => _connStateLabel = 'Menyambung ulang...');
    };

    client.connectionMessage = MqttConnectMessage()
        .withClientIdentifier(clientId)
        .startClean()
        .withWillQos(MqttQos.atMostOnce);

    _client = client;

    try {
      await client.connect();
      if (client.connectionStatus?.state == MqttConnectionState.connected) {
        client.subscribe('$_topicPrefix/#', MqttQos.atMostOnce);
        _mqttSub = client.updates?.listen(_onMqttMessages);
      } else {
        if (mounted) {
          setState(() => _connStateLabel = 'Gagal terhubung');
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() => _connStateLabel = 'Koneksi gagal (cek Wi-Fi/Broker)');
      }
    }
  }

  void _onMqttMessages(List<MqttReceivedMessage<MqttMessage>> events) {
    for (final event in events) {
      final topic = event.topic;
      final pubMsg = event.payload as MqttPublishMessage;
      final payload = MqttPublishPayload.bytesToStringAsString(
        pubMsg.payload.message,
      ).trim();

      if (topic == _topicStatus) {
        setState(() {
          _deviceStatus = payload.toLowerCase();
        });
        continue;
      }

      Map<String, dynamic> data;
      try {
        data = jsonDecode(payload) as Map<String, dynamic>;
      } catch (_) {
        continue;
      }

      final now = DateTime.now();

      if (topic == _topicTelemetry) {
        final hNow = (data['water_level_now'] as num?)?.toDouble() ?? 0.0;
        final rise = (data['rise_speed'] as num?)?.toDouble() ?? 0.0;
        final rain = (data['rain_value'] as num?)?.toInt() ?? 4095;
        final hum = (data['humidity'] as num?)?.toDouble() ?? 75.0;
        final floatAl = (data['float_alert'] as num?)?.toInt() ?? 0;
        final edgePred = (data['edge_pred_30s'] as num?)?.toDouble() ?? hNow;
        final edgeR = (data['edge_risk'] as String?)?.toUpperCase() ?? 'LOW';

        setState(() {
          _lastTelemetryAt = now;
          if (_deviceStatus == 'offline' || _deviceStatus == 'unknown') {
            _deviceStatus = 'online';
          }
          _waterLevelNow = hNow;
          _riseSpeed = rise;
          _rainValue = rain;
          _humidity = hum;
          _floatAlert = floatAl;
          _edgePred30s = edgePred;
          _edgeRisk = edgeR;
          _history.add(WaterSample(now, hNow));
          _pruneOldHistory();
        });
        _maybeTriggerAlarm();
      } else if (topic == _topicRisk) {
        final pred = (data['pred_30s'] as num?)?.toDouble() ?? _edgePred30s;
        final r = (data['risk'] as String?)?.toUpperCase() ?? 'LOW';
        final dt = (data['dt_risk'] as String?)?.toUpperCase() ?? '--';
        final src = (data['source'] as String?) ?? 'python_ml';

        setState(() {
          _lastRiskAt = now;
          _remotePred30s = pred;
          _remoteRisk = r;
          _dtRisk = dt;
          _riskSource = src;
        });
        _maybeTriggerAlarm();
      }
    }
  }

  void _pruneOldHistory() {
    final cutoff = DateTime.now().subtract(const Duration(seconds: 65));
    _history.removeWhere((s) => s.timestamp.isBefore(cutoff));
  }

  // Dual staleness calculations
  int? get _telemetryAgeSec => _lastTelemetryAt == null
      ? null
      : DateTime.now().difference(_lastTelemetryAt!).inSeconds;

  int? get _riskAgeSec => _lastRiskAt == null
      ? null
      : DateTime.now().difference(_lastRiskAt!).inSeconds;

  bool get _isDeviceOffline {
    if (_deviceStatus == 'offline') return true;
    final age = _telemetryAgeSec;
    return age == null || age > _telemetryStaleSec;
  }

  bool get _isEdgeMode {
    if (_isDeviceOffline) return false;
    final rAge = _riskAgeSec;
    return rAge == null || rAge > _riskStaleSec;
  }

  double get _activePred30s => _isEdgeMode ? _edgePred30s : _remotePred30s;

  String get _activeRisk {
    if (_isDeviceOffline) return 'OFFLINE';
    if (_floatAlert == 1) return 'HIGH';
    return _isEdgeMode ? _edgeRisk : _remoteRisk;
  }

  String get _rainLabel {
    // FC-37 analog ADC: dry ~3800-4095, wet drops lower
    if (_rainValue < 1800) return 'Deras';
    if (_rainValue < 3200) return 'Gerimis';
    return 'Kering';
  }

  Future<void> _maybeTriggerAlarm() async {
    if (_isMuted || _isDeviceOffline) return;
    if (_activeRisk != 'HIGH' && _floatAlert != 1) return;

    final now = DateTime.now();
    if (_lastAlertSoundAt != null &&
        now.difference(_lastAlertSoundAt!).inSeconds < _alertCooldownSec) {
      return;
    }
    _lastAlertSoundAt = now;

    HapticFeedback.heavyImpact();
    try {
      await _alertChannel.invokeMethod('playAlarm');
    } catch (_) {
      SystemSound.play(SystemSoundType.alert);
    }
  }

  Color _riskColor(String risk) {
    switch (risk) {
      case 'HIGH':
        return const Color(0xFFDC2626);
      case 'MEDIUM':
        return const Color(0xFFD97706);
      case 'LOW':
        return const Color(0xFF16A34A);
      default:
        return const Color(0xFF64748B);
    }
  }

  String _riskIndonesian(String risk) {
    switch (risk) {
      case 'HIGH':
        return 'TINGGI (BAHAYA)';
      case 'MEDIUM':
        return 'SEDANG (SIAGA)';
      case 'LOW':
        return 'RENDAH (AMAN)';
      default:
        return 'OFFLINE / USANG';
    }
  }

  void _openBrokerSheet() {
    final ipController = TextEditingController(text: _localBrokerIp);
    bool tempLocal = _useLocalBroker;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) {
        return StatefulBuilder(
          builder: (ctx, setModalState) {
            return SafeArea(
              top: false,
              child: Padding(
                padding: EdgeInsets.only(
                  left: 20,
                  right: 20,
                  top: 20,
                  bottom: MediaQuery.of(ctx).viewInsets.bottom + 24,
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Pengaturan Broker MQTT (Port 1883)',
                      style: TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 8),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text(
                        'Gunakan Broker Lokal (Failover Hotspot)',
                      ),
                      subtitle: Text(
                        tempLocal
                            ? 'Mosquitto di Laptop Role 6 (2.4 GHz Hotspot)'
                            : 'Publik: $_publicBroker',
                      ),
                      value: tempLocal,
                      onChanged: (v) => setModalState(() => tempLocal = v),
                    ),
                    if (tempLocal) ...[
                      const SizedBox(height: 8),
                      TextField(
                        controller: ipController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        decoration: const InputDecoration(
                          labelText: 'IP Laptop Mosquitto',
                          hintText: '192.168.43.100',
                          border: OutlineInputBorder(),
                        ),
                      ),
                    ],
                    const SizedBox(height: 16),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        icon: const Icon(Icons.sync),
                        label: const Text('Simpan & Sambungkan Ulang'),
                        onPressed: () async {
                          final ip = ipController.text.trim();
                          setState(() {
                            _useLocalBroker = tempLocal;
                            if (ip.isNotEmpty) _localBrokerIp = ip;
                          });
                          await _saveBrokerPrefs();
                          if (ctx.mounted) Navigator.pop(ctx);
                          await _connectMqtt();
                        },
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final offline = _isDeviceOffline;
    final edgeMode = _isEdgeMode;
    final risk = _activeRisk;
    final riskClr = _riskColor(risk);
    final ageSec = _telemetryAgeSec;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Desa Slinga Flood EWS',
              style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
            ),
            Text(
              _connStateLabel,
              style: const TextStyle(fontSize: 11, color: Colors.black54),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: _isMuted ? 'Aktifkan Suara Alarm' : 'Bisukan Alarm',
            icon: Icon(_isMuted ? Icons.volume_off : Icons.volume_up),
            onPressed: () => setState(() => _isMuted = !_isMuted),
          ),
          IconButton(
            tooltip: 'Ganti Broker MQTT',
            icon: const Icon(Icons.settings_ethernet),
            onPressed: _openBrokerSheet,
          ),
        ],
      ),
      body: SafeArea(
        top: false,
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildStatusBanner(offline, edgeMode, ageSec),
              const SizedBox(height: 12),
              _buildRiskAndPredictionCard(offline, edgeMode, risk, riskClr),
              const SizedBox(height: 12),
              _buildSensorGrid(offline),
              const SizedBox(height: 12),
              _buildChartCard(offline, riskClr),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStatusBanner(bool offline, bool edgeMode, int? ageSec) {
    Color bg;
    Color fg;
    IconData icon;
    String title;
    String subtitle;

    if (offline) {
      bg = const Color(0xFFE2E8F0);
      fg = const Color(0xFF334155);
      icon = Icons.cloud_off;
      title = 'PERANGKAT OFFLINE / DATA USANG';
      subtitle = ageSec == null
          ? 'Menunggu data telemetri pertama dari ESP32...'
          : 'Terakhir diperbarui: ${ageSec}d lalu (status: $_deviceStatus)';
    } else if (edgeMode) {
      bg = const Color(0xFFFEF3C7);
      fg = const Color(0xFF92400E);
      icon = Icons.memory;
      title = 'EDGE MODE (LAPTOP OFFLINE)';
      subtitle =
          'Stream Python ML diam > ${_riskStaleSec}d • Menggunakan prediksi lokal ESP32';
    } else {
      bg = const Color(0xFFDCFCE7);
      fg = const Color(0xFF166534);
      icon = Icons.sensors;
      title = 'LIVE ONLINE • PYTHON ML AKTIF';
      subtitle = 'Diperbarui ${ageSec ?? 0}d lalu • Sumber: $_riskSource';
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: fg.withValues(alpha: 0.35)),
      ),
      child: Row(
        children: [
          Icon(icon, color: fg, size: 24),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: TextStyle(
                    color: fg,
                    fontWeight: FontWeight.w800,
                    fontSize: 13,
                  ),
                ),
                Text(subtitle, style: TextStyle(color: fg, fontSize: 11.5)),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRiskAndPredictionCard(
    bool offline,
    bool edgeMode,
    String risk,
    Color riskClr,
  ) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: riskClr.withValues(alpha: 0.5), width: 1.8),
        boxShadow: [
          BoxShadow(
            color: riskClr.withValues(alpha: 0.12),
            blurRadius: 10,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: riskClr,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  _riskIndonesian(risk),
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.bold,
                    fontSize: 12.5,
                  ),
                ),
              ),
              const Spacer(),
              if (!offline && _floatAlert == 1)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFEE2E2),
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text(
                    'FLOAT 15.5cm!',
                    style: TextStyle(
                      color: Color(0xFFB91C1C),
                      fontWeight: FontWeight.bold,
                      fontSize: 11,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 14),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      edgeMode
                          ? 'Prediksi +30 Detik (Edge ESP32)'
                          : 'Prediksi Ketinggian Air (+30 Detik)',
                      style: const TextStyle(
                        fontSize: 12.5,
                        color: Colors.black54,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      offline
                          ? '-- cm'
                          : '${_activePred30s.toStringAsFixed(1)} cm',
                      style: TextStyle(
                        fontSize: 38,
                        fontWeight: FontWeight.w900,
                        color: offline ? Colors.grey : riskClr,
                        height: 1.05,
                      ),
                    ),
                  ],
                ),
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    'Laju Naik (10d)',
                    style: TextStyle(fontSize: 11.5, color: Colors.grey[600]),
                  ),
                  Text(
                    offline
                        ? '--'
                        : '${_riseSpeed >= 0 ? '+' : ''}${_riseSpeed.toStringAsFixed(1)} cm',
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  if (!offline && !edgeMode)
                    Text(
                      'DT diag: $_dtRisk',
                      style: TextStyle(fontSize: 10.5, color: Colors.grey[500]),
                    ),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSensorGrid(bool offline) {
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      crossAxisSpacing: 10,
      mainAxisSpacing: 10,
      childAspectRatio: 1.9,
      children: [
        _sensorTile(
          icon: Icons.water,
          iconColor: const Color(0xFF0284C7),
          label: 'Tinggi Air Saat Ini',
          value: offline ? '-- cm' : '${_waterLevelNow.toStringAsFixed(1)} cm',
          sub: 'Batas bahaya: 15.0 cm',
        ),
        _sensorTile(
          icon: Icons.umbrella,
          iconColor: const Color(0xFF4F46E5),
          label: 'Status Hujan (FC-37)',
          value: offline ? '--' : _rainLabel,
          sub: offline ? 'ADC: --' : 'ADC: $_rainValue',
        ),
        _sensorTile(
          icon: Icons.water_drop_outlined,
          iconColor: const Color(0xFF0D9488),
          label: 'Kelembapan (DHT22)',
          value: offline ? '-- %' : '${_humidity.toStringAsFixed(1)} %',
          sub: 'Konteks cuaca',
        ),
        _sensorTile(
          icon: Icons.warning_amber_rounded,
          iconColor: _floatAlert == 1 && !offline
              ? const Color(0xFFDC2626)
              : const Color(0xFF16A34A),
          label: 'Float Failsafe',
          value: offline ? '--' : (_floatAlert == 1 ? 'TERPICU' : 'Normal'),
          sub: 'Sensor mekanis 15.5 cm',
        ),
      ],
    );
  }

  Widget _sensorTile({
    required IconData icon,
    required Color iconColor,
    required String label,
    required String value,
    required String sub,
  }) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Row(
            children: [
              Icon(icon, size: 16, color: iconColor),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  label,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 11, color: Colors.black54),
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(
            value,
            style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
          ),
          Text(
            sub,
            style: const TextStyle(fontSize: 10.5, color: Colors.black45),
          ),
        ],
      ),
    );
  }

  Widget _buildChartCard(bool offline, Color riskClr) {
    final now = DateTime.now();
    final historySpots = <FlSpot>[];

    for (final s in _history) {
      final relSec = s.timestamp.difference(now).inMilliseconds / 1000.0;
      if (relSec >= -60.0 && relSec <= 0.5) {
        historySpots.add(
          FlSpot(relSec.clamp(-60.0, 0.0), s.levelCm.clamp(0.0, 22.0)),
        );
      }
    }

    final projectionSpots = <FlSpot>[];
    if (!offline && historySpots.isNotEmpty) {
      projectionSpots.add(FlSpot(0.0, _waterLevelNow.clamp(0.0, 22.0)));
      projectionSpots.add(FlSpot(30.0, _activePred30s.clamp(0.0, 22.0)));
    }

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFFE2E8F0)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Text(
                'Grafik Tinggi Air (60d Lalu -> +30d Prediksi)',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
              ),
            ],
          ),
          const SizedBox(height: 12),
          SizedBox(
            height: 205,
            child: LineChart(
              LineChartData(
                minX: -60,
                maxX: 30,
                minY: 0,
                maxY: 22,
                gridData: const FlGridData(
                  show: true,
                  horizontalInterval: 5,
                  verticalInterval: 30,
                ),
                borderData: FlBorderData(
                  show: true,
                  border: Border.all(color: const Color(0xFFCBD5E1)),
                ),
                extraLinesData: ExtraLinesData(
                  horizontalLines: [
                    HorizontalLine(
                      y: 15.0,
                      color: const Color(0xFFDC2626),
                      strokeWidth: 1.6,
                      dashArray: [6, 4],
                      label: HorizontalLineLabel(
                        show: true,
                        alignment: Alignment.topLeft,
                        style: const TextStyle(
                          color: Color(0xFFDC2626),
                          fontSize: 10,
                          fontWeight: FontWeight.bold,
                        ),
                        labelResolver: (_) => 'Bahaya 15 cm',
                      ),
                    ),
                    HorizontalLine(
                      y: 10.0,
                      color: const Color(0xFFD97706).withValues(alpha: 0.6),
                      strokeWidth: 1.0,
                      dashArray: [4, 4],
                    ),
                  ],
                  verticalLines: [
                    VerticalLine(
                      x: 0.0,
                      color: Colors.black26,
                      strokeWidth: 1.0,
                      dashArray: [3, 3],
                    ),
                  ],
                ),
                titlesData: FlTitlesData(
                  topTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                  rightTitles: const AxisTitles(
                    sideTitles: SideTitles(showTitles: false),
                  ),
                  leftTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      interval: 5,
                      reservedSize: 32,
                      getTitlesWidget: (v, _) => Text(
                        '${v.toInt()}',
                        style: const TextStyle(
                          fontSize: 10,
                          color: Colors.black54,
                        ),
                      ),
                    ),
                  ),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      interval: 30,
                      reservedSize: 22,
                      getTitlesWidget: (v, _) {
                        String text;
                        if (v == -60) {
                          text = '-60d';
                        } else if (v == -30) {
                          text = '-30d';
                        } else if (v == 0) {
                          text = 'Kini';
                        } else if (v == 30) {
                          text = '+30d';
                        } else {
                          text = '';
                        }
                        return Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text(
                            text,
                            style: const TextStyle(
                              fontSize: 10,
                              color: Colors.black54,
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                ),
                lineBarsData: [
                  LineChartBarData(
                    spots: historySpots.isEmpty
                        ? [const FlSpot(0, 0)]
                        : historySpots,
                    isCurved: true,
                    color: offline ? Colors.grey : const Color(0xFF0284C7),
                    barWidth: 2.6,
                    dotData: const FlDotData(show: false),
                    belowBarData: BarAreaData(
                      show: historySpots.isNotEmpty,
                      color: (offline ? Colors.grey : const Color(0xFF0284C7))
                          .withValues(alpha: 0.12),
                    ),
                  ),
                  if (projectionSpots.isNotEmpty)
                    LineChartBarData(
                      spots: projectionSpots,
                      isCurved: false,
                      color: riskClr,
                      barWidth: 2.6,
                      dashArray: [6, 4],
                      dotData: const FlDotData(show: true),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
