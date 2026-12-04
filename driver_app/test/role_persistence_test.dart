import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:kriya360_driver/main.dart';

void main() {
  setUp(() { FlutterSecureStorage.setMockInitialValues({}); });
  testWidgets('Saved driver role skips role gateway', (tester) async {
    SharedPreferences.setMockInitialValues({'kriya_account_role': 'driver', 'kriya_role_confirmed_v2006': true});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    expect(find.text('Welcome, Driver!'), findsOneWidget);
    expect(find.text('Choose how you use KRIYA360.'), findsNothing);
  });
  testWidgets('Saved merchant role skips role gateway', (tester) async {
    SharedPreferences.setMockInitialValues({'kriya_account_role': 'merchant', 'kriya_role_confirmed_v2006': true});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    expect(find.text('Welcome, merchant!'), findsOneWidget);
    expect(find.text('Choose how you use KRIYA360.'), findsNothing);
  });
  testWidgets('Legacy role without confirmation presents gateway', (tester) async {
    SharedPreferences.setMockInitialValues({'kriya_account_role': 'merchant'});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    expect(find.text('Choose how you use KRIYA360.'), findsOneWidget);
  });
  testWidgets('First launch presents account selection', (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    expect(find.text('Choose how you use KRIYA360.'), findsOneWidget);
  });
  testWidgets('Explicit confirmation saves selected merchant role', (tester) async {
    SharedPreferences.setMockInitialValues({'kriya_merchant_intro_seen': true});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('I’m a merchant'));
    await tester.tap(find.text('I’m a merchant'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Confirm and continue'));
    await tester.pumpAndSettle();
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('kriya_role_confirmed_v2006'), true);
    expect(prefs.getString('kriya_account_role'), 'merchant');
    expect(find.text('Welcome, merchant!'), findsOneWidget);
  });
  testWidgets('Cancelling confirmation does not save a role', (tester) async {
    SharedPreferences.setMockInitialValues({});
    await tester.pumpWidget(const KriyaApp());
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('I’m a merchant'));
    await tester.tap(find.text('I’m a merchant'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getBool('kriya_role_confirmed_v2006'), isNull);
    expect(prefs.getString('kriya_account_role'), isNull);
    expect(find.text('Choose how you use KRIYA360.'), findsOneWidget);
  });
}
