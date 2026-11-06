# Commercial Invoice v1

Extract only the declared labeled fields from the canonical fixture: invoice
number, beneficiary, currency, total and ports. Each non-null value retains its
source region. Do not infer a beneficiary from a buyer/consignee block or a
port from an address. Cross-document amount and port comparisons are packet
rules and are intentionally not made here.
