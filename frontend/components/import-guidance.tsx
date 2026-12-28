import Link from "next/link";

export function ImportGuidance() {
  return (
    <section aria-labelledby="import-guidance" className="space-y-4 rounded-xl border border-border bg-white p-5 md:p-6">
      <h2 id="import-guidance" className="text-xl font-semibold">Prepare a sample sales CSV</h2>
      <p>In a configured local setup, sign in and open the dashboard to import this file. Use synthetic rows only.</p>
      <p lang="bn">লোকাল সেটআপে সাইন ইন করে ড্যাশবোর্ড থেকে এই ফাইল আপলোড করা যায়। শুধু কৃত্রিম বিক্রির তথ্য ব্যবহার করুন।</p>
      <dl className="grid gap-4 sm:grid-cols-2">
        <div><dt className="font-semibold">Required columns</dt><dd className="break-words text-sm">order_id, line_id, order_date, product_name, quantity, unit_price</dd></div>
        <div><dt className="font-semibold">Optional columns</dt><dd className="break-words text-sm">order_time, sku, discount_amount</dd></div>
        <div><dt className="font-semibold">Stable IDs</dt><dd className="text-sm">Keep leading zeros. Order IDs can repeat; each line ID must be unique.</dd></div>
        <div><dt className="font-semibold">BDT · Asia/Dhaka</dt><dd className="text-sm">Use YYYY-MM-DD dates, optional HH:mm:ss times, and decimal BDT prices with at most two decimal places.</dd></div>
      </dl>
      <p className="text-sm">Validation rejects invalid rows, duplicate line IDs, inconsistent order dates or times, and discounts exceeding line gross revenue. File limits: 5 MB and 10,000 data rows.</p>
      <p lang="bn" className="text-sm">তারিখ YYYY-MM-DD ফরম্যাটে লিখুন। প্রতিটি বিক্রয় লাইনের ID আলাদা রাখুন এবং দাম টাকায় লিখুন।</p>
      <nav aria-label="Preview information" className="flex flex-wrap gap-4">
        <Link className="underline" href="/privacy">Privacy notice preview</Link>
        <Link className="underline" href="/terms">Terms preview</Link>
      </nav>
    </section>
  );
}
