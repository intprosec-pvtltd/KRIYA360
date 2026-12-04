import 'dart:convert';
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

class AccountRecovery extends StatefulWidget {
  final String origin, role, identifier;
  final bool lockIdentifier;
  const AccountRecovery({super.key, required this.origin, required this.role, this.identifier = '',this.lockIdentifier=false});
  @override
  State<AccountRecovery> createState() => _AccountRecoveryState();
}
class _AccountRecoveryState extends State<AccountRecovery> {
  late final identity = TextEditingController(text: widget.identifier);
  final code = TextEditingController(), secret = TextEditingController(), repeat = TextEditingController();
  bool sent = false, busy = false;
  int cooldown=0;
  Timer? countdown;
  void startCooldown(){countdown?.cancel();cooldown=60;countdown=Timer.periodic(const Duration(seconds:1),(t){if(!mounted){t.cancel();return;}setState(()=>cooldown--);if(cooldown<=0)t.cancel();});}
  String? message;
  bool get merchant => widget.role == 'merchant';
  @override
  void dispose() { countdown?.cancel(); identity.dispose(); code.dispose(); secret.dispose(); repeat.dispose(); super.dispose(); }
  Future<void> submit(bool confirm) async {
    if (busy || (!confirm && cooldown>0)) return;
    if (identity.text.trim().isEmpty || (confirm && (secret.text != repeat.text || !RegExp(r'^\d{6}$').hasMatch(code.text)))) {
      setState(() => message = 'Enter your registered contact, six-digit code and matching new credentials.'); return;
    }
    if (confirm && (merchant ? (secret.text.length<12||secret.text.length>128||!RegExp(r'[A-Za-z]').hasMatch(secret.text)||!RegExp(r'\d').hasMatch(secret.text)) : !RegExp(r'^\d{6,12}$').hasMatch(secret.text))) { setState(()=>message=merchant?'Use 12–128 characters with letters and numbers.':'Use a 6–12 digit PIN.');return; }
    setState(() { busy = true; message = null; });
    try {
      final response = await http.post(Uri.parse('${widget.origin.replaceFirst(RegExp(r'/+$'), '')}/api/auth/recovery/${confirm ? 'confirm' : 'request'}'), headers: {'Content-Type':'application/json'}, body: jsonEncode({'role':widget.role,'identifier':identity.text.trim(),if(confirm)'code':code.text,if(confirm)'new_secret':secret.text})).timeout(const Duration(seconds:30));
      final data = jsonDecode(response.body);
      if (!mounted) return;
      if (response.statusCode != 200) { setState(() => message = data is Map && data['detail'] is String ? data['detail'] as String : 'Check your details and try again.'); return; }
      if (confirm) { Navigator.pop(context,true); return; }
      setState(() {sent = true; message = data['message'] as String;startCooldown();});
    } catch (_) { if (mounted) setState(() => message = 'Unable to complete recovery. Check your connection or contact management.'); }
    finally { if (mounted) setState(() => busy = false); }
  }
  @override
  Widget build(BuildContext context) => Scaffold(appBar:AppBar(title:Text(merchant?'Reset password':'Reset security PIN')),body:SafeArea(child:ListView(padding:const EdgeInsets.all(24),children:[
    Text(merchant?'Recover your account using your registered email.':'Recover your account using your registered mobile number.'),const SizedBox(height:20),
    TextField(controller:identity,enabled:!sent&&!busy&&!widget.lockIdentifier,keyboardType:merchant?TextInputType.emailAddress:TextInputType.phone,decoration:InputDecoration(labelText:merchant?'Registered email':'Registered phone')),
    if(sent)...[const SizedBox(height:16),TextField(controller:code,keyboardType:TextInputType.number,maxLength:6,decoration:const InputDecoration(labelText:'Verification code')),TextField(controller:secret,obscureText:true,keyboardType:merchant?TextInputType.text:TextInputType.number,decoration:InputDecoration(labelText:merchant?'New password':'New PIN',helperText:merchant?'12–128 characters, letters and numbers':'6–12 digits')),TextField(controller:repeat,obscureText:true,decoration:const InputDecoration(labelText:'Confirm new credential'))],
    if(message!=null) Padding(padding:const EdgeInsets.symmetric(vertical:16),child:Text(message!)),const SizedBox(height:16),
    FilledButton(onPressed:busy?null:()=>submit(sent),child:Text(busy?'Please wait…':sent?'Reset and sign in':'Send verification code')),
    if(sent) TextButton(onPressed:busy||cooldown>0?null:()=>submit(false),child:Text(cooldown>0?'Resend in ${cooldown}s':'Resend code')),
    if(sent) TextButton(onPressed:busy?null:()=>setState((){sent=false;code.clear();secret.clear();repeat.clear();message=null;}),child:const Text('Change registered contact')),
    const Text('If you cannot access your registered contact, contact management. Never share your code.')
  ])));
}
