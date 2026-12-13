import Link from "next/link";

export default function Page() {
  return (
    <article className="mx-auto max-w-3xl space-y-6 rounded-xl border border-border bg-white p-6 md:p-8">
      <h1 className="text-3xl font-bold">Privacy notice — development preview</h1>
      <p role="note">Draft for owner review. This is not a production privacy policy.</p>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">What you can use today</h2>
        <p>Explore synthetic sales and mining examples only. Do not submit real customer records, passwords or business credentials. Live account and CSV import features are not enabled in this preview.</p>
        <p lang="bn">শুধু কৃত্রিম বিক্রয় ও বিশ্লেষণের উদাহরণ দেখুন। প্রকৃত গ্রাহকের তথ্য, পাসওয়ার্ড বা ব্যবসার গোপন তথ্য দেবেন না।</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">Planned data handling</h2>
        <p>The planned import design uses private tenant-scoped storage and temporary normalized staging for at most 24 hours. Raw uploads are intended to be discarded. These controls are not yet an enabled import service.</p>
        <p>Account deletion, backup retention and hosting policies require verification before real data is accepted. Immediate erasure from every backup is not promised.</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">AI processing</h2>
        <p>No live AI provider is connected to this preview. Any future mock results must be labelled as mock, not live analysis.</p>
        <p lang="bn">এই সংস্করণে কোনো সক্রিয় AI সেবা যুক্ত নেই। ভবিষ্যতে পরীক্ষামূলক ফলাফলকে বাস্তব AI ফলাফল বলা হবে না।</p>
      </section>
      <nav aria-label="Privacy navigation" className="flex flex-wrap gap-4">
        <Link className="underline" href="/">Return home</Link>
        <Link className="underline" href="/terms">Terms preview</Link>
      </nav>
    </article>
  );
}
