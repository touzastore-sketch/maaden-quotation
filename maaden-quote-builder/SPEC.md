FULL BUILD AND CONTINUATION PROMPT: "MAADEN QUOTE BUILDER" (offline business app for Maaden Steel Works W.L.L., Doha, Qatar)
Version: 30 Nov 2026 (includes direct-add projects, leave with last-return/departure/return dates, residency cost deducted from total dues, and the PDF top-bar fix).

======================================================================
0. WHAT TO BUILD
======================================================================
Build ONE self-contained file, Maaden.html (plain HTML + CSS + vanilla JavaScript, no frameworks, no CDN, no external fonts, images or requests of any kind). It must work completely offline when opened from a file. All images (logo, letterhead art) are embedded as base64 inside the file. Data is stored in the browser's localStorage under ONE key: mqb_7f3a9c2e41_maaden_quote_builder_data_v1 (a single JSON object called db). The whole app UI and all PDFs are in ENGLISH.

General rules:
- Every number is shown with two decimals and thousands separators (1,234.50). Currency label default "Q.R." (editable).
- Dates are stored as YYYY-MM-DD and shown dd/mm/yyyy.
- Typing in any input must NOT re-render the page on each keystroke. Save on change/blur or update only the totals area. Search boxes must filter while keeping focus.
- Backward compatibility: a function ensure() runs on load, creates every missing array/setting with its default.
- Never use alert() inside loops; confirm() only for deletes.
- Optional app PIN lock (Settings). Empty = no lock.

======================================================================
1. LAYOUT AND STYLE
======================================================================
Desktop: left sidebar (178px) with a navy gradient (#16396b to #0b1f3d), white logo at top with caption "Quote Builder", nav items, bottom orange "+ New Quotation" button and "Lock App" button. Main area scrolls, background #f0f4fa, text #1b2a41, font Segoe UI/Arial 13px.
Sidebar items: Overview, Quotations, Quote Studio, Projects, Purchases, Suppliers, Invoices, Statements, Petty Cash & Costs, Reports, Workers, Clients, Item Catalog, Settings.
Phone layout (max-width: 820px): sticky top bar #mbar with hamburger and title, slide-over drawer #side (240px), 2 stat tiles per row, 1-col forms, sideways table scroll inside card, 16px inputs, >=40px buttons/nav items.

======================================================================
2-13. FULL MODULES & TESTS
======================================================================
- Quotations & Quote Studio, @page letterhead PDFs (printDoc), Projects (including direct-add & edit), Sales Invoices, Statements, Suppliers & Purchases (line-level categories), Petty Cash & Company Costs (costEntries), Accounting Reports, Clients, Item Catalog, Workers (List, Overtime, Monthly Payroll with 26/custom unpaid divisor & 30 penalty divisor, Leave & Gratuity per Qatar Labour Law No. 14 of 2004 with last-return/departure/return & residency deduction), Settings & Backup (.json), Electron packaging config, Acceptance Tests (Section 11).

======================================================================
14. CONTINUATION MODULES (THROUGH DEC 2026)
======================================================================
- Multi-project & Selected-project Quotations; Advance Payment setup, split installments (`isAdvReceipt`), legacy summary reconciliation/undo, per-project Early Advance Invoicing, and numbered Advance Payment Invoice workflow at project close or early mode.
- Outgoing Local Purchase Orders (`db.lpos`, ` Materials` label for `Goods` type), separate `Purchase Items` catalog (`db.lpoCatalog`), draft watermark, immutable issued snapshots, revisions/cancellations, linked vendor invoices & payments without duplicate posting.
- Cash Sales Invoice destination routing (`Petty cash` preselected on new cash invoices, `Bank` option with separate `bankPostDate`, legacy invoice review queue, Petty Cash-to-Bank internal transfers).
- Partner Current Accounts (`db.partners`, `db.partnerTx`, +owed to partner / -partner owes company sign convention, opening balance cutoff preview/audit trail, partner-paid expenses & supplier payments, cash/bank partner transfers) and Petty Cash Opening Balance + Count Reconciliation (`db.pettyCounts`).
- Issued Cheques & Bank Accounts (`db.bankAccounts` exact selection/preselection when 1 active, `bankPostDate` confirmation preview & link to existing debit without duplicate posting, separate `retDate`/`exp` on held Guarantees, `Reversed` cheques retaining original debit + separate reversal deposit, payee autocomplete `chq_payee` saved only on commit).
- Rent Contracts (`db.rentContracts`, `rent` view): draft cheque schedules, validation of positive amounts & duplicate cheque numbers on same bank account, review preview & batch addition to Issued Cheques (`purp: 'Rent'`, `postReq: 1`) without bank debit until confirmed posting.
- Monthly Payroll enhancements: monthly OT entry (`otMonthHrs`, `otMonthMult`, `otMonthRate`) with explicit `otMode` choice when daily OT exists (never summing both or deleting daily history), optional monthly `bonus` in Monthly Entry, plain monthly `Transport allowance` (`w.transport`) and `Housing allowance` (`w.housing`) beside `Food allowance` (`blank = 0`) on Add/Edit Worker and Workers table/print/totals (`basic + food + transport + housing`, separate lines in Monthly Payroll, Payroll Sheet, and Payslip, excluded from OT/absence/penalty bases; legacy contract/checkbox fields retained in storage for audit only after one-time `allowPlainV1` migration), lightweight dated Salary change history (`w.salHist[]` with initial baseline preservation, mid-month review flagging, direct-edit confirmation/effective-date guard, and unpaid-month Payroll Review), legacy paid no-snapshot flagging without recalculation, overlapping one-off `r.transport` defaulting to saved entry with `trMode` choice, plus Worker Advances (`db.expenses` `cat: 'Worker advance'`) supporting Bank account selection & verified outflow linking without salary-paid flag or duplicate outflow.
- Project Profitability by Year (`_calcProjProfitY`): Invoiced basis using issued pre-VAT claims net of separately billed advance recovery (excluding drafts, proformas, and retention releases; preserving doc-level `docAdvOff`), Collected basis using actual receipt date + optional `Opening Collections by Year` (`collByYear`) & `Verified Opening Billed by Year` (`billedByYear`) with unassigned history excluded and flagged, unallocated costs in cost-only years, CSV & Print exports.
- Opening Supplier Bills (`db.supOpenBills`) & Multi-Bill Payment Allocation (`allocs[]` on `db.spay`): carried-forward unpaid bills strictly predating cutoff with duplicate ref check, optional due date (`Due date unknown`), zero stock/cost/VAT/cash effect, single supplier payment allocated across multiple regular & opening bills with unapplied tracking, exact bank account/verified outflow linking, and Payables ageing with `Due date unknown`.
- Activity Log, Safe Draft Undo, Audited Supplier Payment Corrections & Separate Company Costs View:
  - `db.activityLog` records drafts, posted actions, and financial corrections with timestamp, user, action, stable IDs/refs, field diffs, related IDs, and parent links (`parentEventId`, `undoneByEventId`), without fabricating historical events.
  - Safe Undo (`_actPreviewUndo` / `_actConfirmUndo`) operates strictly on verified non-posted unchanged drafts (Draft Quotes, Draft LPOs, Draft Invoices, Draft Rent Contracts) with live dependency/staleness checks and atomic rollback (`_commitWithAudit`).
  - Three audited Supplier Payment actions on parent `db.spay` ID (`#sp_act_panel`): A. **Void erroneous entry** (real-transfer verification, derived-line exclusion or linked `spay_void_corr` internal correction on exclusively app-generated `bankTx`, blocking real/imported/shared/unknown links, releasing allocations without modifying bills or creating refunds), B. **Correct date** (conclusive source verification, cutoff/period guards, preserving distinct `bankPostDate` / `chqDate` / `bt.date` by default and allowing audited correction on exclusively app-generated movements only when explicitly requested), C. **Allocate unapplied payment** (same-supplier open regular/opening bills, reconciliation invariant verification, stale-balance guard, unchanged net payable and cash/bank counts).
  - Separated `Petty Cash` (`view == 'petty'`) and `Company Costs` (`view == 'costs'`) destinations, removing mixed `All`/`Company costs` pills from Petty Cash while keeping ledger calculations, row ownership, read-only guards, and reports unchanged.
