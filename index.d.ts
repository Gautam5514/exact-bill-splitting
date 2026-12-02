// Type definitions for exact-bill-splitting
// Money is always an integer number of minor units (paise, cents): use bigint,
// or a safe integer number where an "Int" is accepted.

/** An integer amount in minor units. */
export type Int = bigint | number;
/** A person or member identifier. */
export type Id = string;

/** Exact rational number backed by BigInt (always reduced, positive denominator). */
export declare class Q {
  readonly n: bigint;
  readonly d: bigint;
  constructor(n: bigint | number, d?: bigint | number);
  /** Coerce a bigint, an integer number, a Q or a decimal string. */
  static of(x: Q | bigint | number | string): Q;
  /** Exact decimal string to fraction, e.g. "33.335" -> 6667/200. */
  static dec(s: string): Q;
  add(o: Q | bigint | number | string): Q;
  sub(o: Q | bigint | number | string): Q;
  mul(o: Q | bigint | number | string): Q;
  div(o: Q | bigint | number | string): Q;
  cmp(o: Q | bigint | number | string): -1 | 0 | 1;
  floor(): bigint;
  isZero(): boolean;
  toString(): string;
  toNumber(): number;
}

/** ISO 4217 minor-unit exponents supported out of the box. */
export declare const EXPONENT: Readonly<Record<string, number>>;

/** Exact decimal string ("1234.56") to minor units; throws on too many decimals. */
export declare function toMinor(decimalString: string | number, currency?: string): bigint;
/** Minor units to a decimal string, e.g. 123456n -> "1234.56". */
export declare function formatMinor(minor: bigint, currency?: string): string;
/** Convert one amount at one frozen decimal rate, rounding half-up. */
export declare function convert(minor: bigint, from: string, to: string, rate: string): bigint;

export type TieBreak = "hash" | "payer" | "order";

export interface HamiltonOptions {
  /** Salt for the hash tie-break (use the bill id so ties rotate across bills). */
  salt?: string;
  /** "hash" (default, fair on average), "payer" (payer first) or "order". */
  tieBreak?: TieBreak;
  payerId?: Id | null;
}

/** Largest-remainder rounding of exact quotas that sum to a whole number. */
export declare function hamilton(ids: Id[], quotas: Q[], options?: HamiltonOptions): bigint[];

interface BillBase {
  /** Bill total in minor units. */
  total: Int;
  /** Bill id, used as the tie-break salt. */
  id?: string;
  tieBreak?: TieBreak;
  payerId?: Id | null;
}

export interface EqualBill extends BillBase { type: "equal"; participants: Id[] }
export interface ExactBill extends BillBase { type: "exact"; amounts: { id: Id; minor: Int }[] }
export interface PercentBill extends BillBase {
  type: "percent";
  /** Percentages as decimal strings or numbers; must sum to exactly 100. */
  percents: { id: Id; percent: string | number }[];
}
export interface SharesBill extends BillBase { type: "shares"; shares: { id: Id; shares: string | number }[] }
export interface AdjustmentBill extends BillBase {
  type: "adjustment";
  participants: Id[];
  /** Fixed extra (minor units) per person; the rest is split equally. */
  adjustments?: Record<Id, Int>;
}
export interface SegmentsBill extends BillBase {
  type: "segments";
  /** Each segment (night, day, leg) is split equally among those present. */
  segments: { cost: Int; present: Id[] }[];
}
export interface RouteBill extends BillBase {
  type: "route";
  /** Riders in drop-off order with the meter reading at their drop. */
  riders: { id: Id; meter: Int }[];
}
export interface ItemizedCharge {
  kind: "tax" | "tip" | "service" | "fee" | "discount";
  /** Percentage of the applicable subtotal, as a decimal string or number. */
  rate?: string | number;
  /** Fixed amount in minor units (used when rate is absent). */
  minor?: Int;
  /** Indexes of the items it applies to (default: all items). */
  appliesTo?: number[];
  /** "proportional" (default) or "equal". */
  basis?: "proportional" | "equal";
}
export interface ItemizedBill extends BillBase {
  type: "itemized";
  items: { name?: string; minor: Int; users: Id[]; weights?: Record<Id, string | number> }[];
  charges?: ItemizedCharge[];
  /** Extra people who share equal fees but ordered no items. */
  participants?: Id[];
  /** Allowed gap between items+charges and the printed total (minor units). */
  toleranceMinor?: Int;
}

export type Bill =
  | EqualBill | ExactBill | PercentBill | SharesBill | AdjustmentBill
  | SegmentsBill | RouteBill | ItemizedBill;

export interface Share {
  id: Id;
  /** Rounded share in minor units. */
  minor: bigint;
  /** Exact quota as a reduced fraction string, e.g. "10000/3". */
  exact: string;
}
export interface SplitResult {
  shares: Share[];
  /** Largest |share - exact quota| in minor units (always < 1). */
  maxError: number;
}

/** Split one bill exactly: shares sum to the total and stay within one unit of fair. */
export declare function split(bill: Bill): SplitResult;
/** Prorate an amount by days present. */
export declare function prorate(total: Int, periods: { id: Id; days: Int }[], options?: Omit<BillBase, "total">): SplitResult;

export interface LedgerEntry {
  id?: string;
  payers: { id: Id; minor: Int }[];
  shares: { id: Id; minor: Int }[];
}
/** Net balances (paid - owed) per member; positive means the member is owed. */
export declare function netBalances(entries: LedgerEntry[]): Map<Id, bigint>;

export type Balances = Map<Id, bigint> | Record<Id, Int>;
export interface Transfer { from: Id; to: Id; minor: bigint }
export interface SettleResult {
  transfers: Transfer[];
  /** True when the plan is proved to use the fewest possible transfers. */
  optimal: boolean;
  /** A lower bound on the number of transfers (equals transfers.length when optimal). */
  lowerBound: number;
  /** The zero-sum groups the plan settles independently. */
  groups: Id[][];
}

/** Members (with non-zero balance) solved exactly by the subset dynamic program. */
export declare const EXACT_LIMIT: number;
/** Minimum-transfer settlement, verified, with greedy fallback. */
export declare function settle(balances: Balances): SettleResult;
/** Independent check: positive integer transfers that clear every balance. */
export declare function verify(balances: Balances, transfers: Transfer[]): boolean;
/** Baseline largest-debtor / largest-creditor settlement. */
export declare function settleGreedy(balances: Balances): Transfer[];
