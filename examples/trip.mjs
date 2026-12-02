// A Goa trip, end to end: split four kinds of bills, net the ledger, settle up.
// Run: npm run example
import { split, netBalances, settle, verify, toMinor, formatMinor } from "../src/index.js";

const people = ["Asha", "Bunty", "Chirag", "Deepa"];
const rs = (minor) => `Rs ${formatMinor(minor, "INR")}`;

// 1. Hotel: 3 nights at Rs 6,000; Deepa left after night 1.
const hotel = split({
  id: "hotel",
  type: "segments",
  total: toMinor("18000"),
  segments: [
    { cost: toMinor("6000"), present: people },
    { cost: toMinor("6000"), present: ["Asha", "Bunty", "Chirag"] },
    { cost: toMinor("6000"), present: ["Asha", "Bunty", "Chirag"] },
  ],
});

// 2. Dinner: itemised, 5% GST and a 10% tip on food, a Rs 200 coupon.
const dinner = split({
  id: "dinner",
  type: "itemized",
  total: toMinor("2675"),
  items: [
    { name: "Fish thali", minor: toMinor("1200"), users: ["Asha", "Bunty"] },
    { name: "Veg biryani", minor: toMinor("500"), users: ["Chirag"] },
    { name: "Drinks", minor: toMinor("800"), users: people },
  ],
  charges: [
    { kind: "discount", minor: toMinor("200") },
    { kind: "tax", rate: "5" },
    { kind: "tip", rate: "10" },
  ],
});

// 3. Taxi to the airport, dropping people off along one route.
const taxi = split({
  id: "taxi",
  type: "route",
  total: toMinor("900"),
  riders: [
    { id: "Deepa", meter: toMinor("300") },
    { id: "Chirag", meter: toMinor("500") },
    { id: "Asha", meter: toMinor("900") },
  ],
});

// 4. Scooter rental: equal split of an amount that does not divide evenly.
const scooter = split({ id: "scooter", type: "equal", total: toMinor("1000"), participants: people });

for (const [name, r] of Object.entries({ hotel, dinner, taxi, scooter })) {
  console.log(`\n${name}: ${r.shares.map((s) => `${s.id} ${rs(s.minor)}`).join(", ")}  (max error ${r.maxError.toFixed(3)} paise)`);
}

// Who paid what.
const ledger = [
  { id: "hotel", payers: [{ id: "Asha", minor: toMinor("18000") }], shares: hotel.shares },
  { id: "dinner", payers: [{ id: "Bunty", minor: toMinor("2675") }], shares: dinner.shares },
  { id: "taxi", payers: [{ id: "Chirag", minor: toMinor("900") }], shares: taxi.shares },
  { id: "scooter", payers: [{ id: "Deepa", minor: toMinor("1000") }], shares: scooter.shares },
];
const balances = netBalances(ledger);
console.log("\nbalances:", [...balances].map(([id, v]) => `${id} ${v >= 0n ? "+" : ""}${rs(v)}`).join(", "));

const plan = settle(balances);
console.log(`\nsettle up in ${plan.transfers.length} payment(s)${plan.optimal ? " (proved minimum)" : ""}:`);
for (const t of plan.transfers) console.log(`  ${t.from} pays ${t.to} ${rs(t.minor)}`);
console.log("verified:", verify(balances, plan.transfers));
