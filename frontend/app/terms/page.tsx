import Link from "next/link";

export default function Page() {
  return (
    <article className="mx-auto max-w-3xl space-y-6 rounded-xl border border-border bg-white p-6 md:p-8">
      <h1 className="text-3xl font-bold">Terms — development preview</h1>
      <p role="note">Draft for owner review. Commercial terms and production release are not approved.</p>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">Preview use</h2>
        <p>This development preview is available without a paid subscription. Use only synthetic examples; do not upload real customer records or credentials.</p>
        <p lang="bn">এটি পরীক্ষামূলক সংস্করণ। শুধু কৃত্রিম তথ্য ব্যবহার করুন; বাস্তব গ্রাহকের তথ্য বা গোপন তথ্য দেবেন না।</p>
      </section>
      <section className="space-y-2">
        <h2 className="text-xl font-semibold">Analytics limitations</h2>
        <p>Revenue is not profit. Example analytics do not represent your business or guarantee future sales. Live forecasts, account features and production reports are not enabled here.</p>
        <p lang="bn">বিক্রয় থেকে প্রাপ্ত আয় লাভ নয়। উদাহরণের ফলাফল ভবিষ্যতের বিক্রয়ের নিশ্চয়তা দেয় না।</p>
      </section>
      <nav aria-label="Terms navigation" className="flex flex-wrap gap-4">
        <Link className="underline" href="/">Return home</Link>
        <Link className="underline" href="/privacy">Privacy notice preview</Link>
      </nav>
    </article>
  );
}
