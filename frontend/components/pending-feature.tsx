import Link from "next/link";
export function PendingFeature({title, batch}: {title:string;batch:string}) {
  return <section className="max-w-2xl rounded-xl border border-border bg-white p-6"><p className="text-sm font-medium text-primary">Not enabled · {batch}</p><h1 className="my-3 text-3xl font-bold">{title}</h1><p>Only the development foundation is available. No accounts, uploads, private workspace data, or provider integrations are active. Do not enter customer information or credentials.</p><Link href="/" className="mt-5 inline-block font-semibold text-primary underline">Return home</Link></section>;
}
