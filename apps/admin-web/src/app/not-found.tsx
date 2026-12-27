import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto flex min-h-[50vh] max-w-lg flex-col items-center justify-center gap-4 px-4 text-center">
      <h1 className="text-2xl font-semibold text-onSurface">Page not found</h1>
      <p className="text-onSurfaceVariant">The page you requested does not exist or was moved.</p>
      <Link href="/" className="text-primary-600 underline">
        Back to home
      </Link>
    </div>
  );
}
