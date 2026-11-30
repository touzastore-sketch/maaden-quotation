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
