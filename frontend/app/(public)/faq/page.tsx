const ITEMS = [
  ["How do I open an account?", "Register, verify your email, upload an identity document and submit KYC. After our team approves it, apply for an account."],
  ["Why is my beneficiary pending?", "Every new or changed payee is reviewed by staff before money can be sent to it."],
  ["How do I turn on two-factor authentication?", "Open Settings, start setup, add the key to an authenticator app and confirm with a code."],
  ["I think someone else used my login.", "Change your password immediately. This signs out every other device. You can also review active sessions in Settings."],
  ["Can I unblock my card myself?", "Yes, if you blocked it. Cards blocked by the bank need support."],
];

export default function Faq() {
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-6 text-4xl font-extrabold">Questions</h1>
      {ITEMS.map(([q, a]) => (
        <details key={q} className="glass mb-3 rounded-2xl p-4">
          <summary className="cursor-pointer font-semibold">{q}</summary>
          <p className="mt-2 text-sm text-muted-foreground">{a}</p>
        </details>
      ))}
    </div>
  );
}
