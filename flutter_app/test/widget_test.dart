import 'package:flutter_test/flutter_test.dart';
import 'package:slinga_flood_ews/main.dart';

void main() {
  testWidgets('Dashboard renders title', (WidgetTester tester) async {
    await tester.pumpWidget(const SlingaFloodApp());
    expect(find.text('Desa Slinga Flood EWS'), findsOneWidget);
  });
}
