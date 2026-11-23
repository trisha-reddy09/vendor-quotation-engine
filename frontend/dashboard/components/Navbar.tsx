"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { can, clearSession, useUser, type PERMISSIONS } from "../src/lib/auth";

const links: { href: string; label: string; needs?: keyof typeof PERMISSIONS }[] = [
  { href: "/", label: "Dashboard" },
  { href: "/rfqs", label: "RFQs" },
  { href: "/extraction", label: "AI PDF Extraction", needs: "write" },
  { href: "/vendors", label: "Vendor List" },
  { href: "/quote-comparison", label: "Quote Comparison" },
  { href: "/rankings", label: "Vendor Rankings" },
  { href: "/users", label: "Users", needs: "manageUsers" },
];

const ROLE_STYLE: Record<string, string> = {
  admin: "bg-rose-500",
  procurement: "bg-indigo-500",
  sales: "bg-emerald-600",
  executive: "bg-amber-500",
};

export default function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const user = useUser();

  return (
    <nav className="flex min-h-screen w-56 flex-col bg-slate-900 p-4 text-white">
      <h2 className="mb-6 text-lg font-bold">Quotation Engine</h2>
      <ul className="space-y-2">
        {links
          .filter((l) => !l.needs || can(user, l.needs))
          .map((l) => (
            <li key={l.href}>
              <Link
                href={l.href}
                className={`block rounded px-3 py-2 ${
                  (l.href === "/" ? pathname === "/" : pathname.startsWith(l.href)) ? "bg-blue-600" : "hover:bg-slate-700"
                }`}
              >
                {l.label}
              </Link>
            </li>
          ))}
      </ul>

      {user && (
        <div className="mt-8 rounded-lg bg-slate-800 p-3 text-sm">
          <p className="font-semibold">{user.full_name}</p>
          <p className="truncate text-xs text-slate-400">{user.email}</p>
          <span className={`mt-2 inline-block rounded-full px-2 py-0.5 text-xs font-bold capitalize ${ROLE_STYLE[user.role]}`}>
            {user.role}
          </span>
        </div>
      )}

      <button
        onClick={() => {
          clearSession();
          router.replace("/login");
        }}
        className="mt-4 w-full rounded bg-red-600 px-3 py-2 text-left hover:bg-red-700"
      >
        Logout
      </button>
    </nav>
  );
}
