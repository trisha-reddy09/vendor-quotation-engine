
// Shows rupees the Indian way: 120000 -> "Rs. 1,20,000"
export function formatRupees(n) {
  return "Rs. " + new Intl.NumberFormat("en-IN").format(n);
}

// "2026-08-03" -> "03-08-2026" (Indian day-month-year order)
export function formatDate(iso) {
  if (!iso) return "-";
  return String(iso).slice(0, 10).split("-").reverse().join("-");
}
