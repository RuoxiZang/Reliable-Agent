# User-reviewed 33-case evaluation

Offline manual adjudication; generated responses are unchanged. Mechanical citation matching and reviewed citation acceptance are reported separately.

# Full-context evaluation (33 questions)

Run status: complete. Valid responses: 33/33; output-validation failures: 0; API/execution errors: 0.
Behavior correct among valid responses: 33/33; successful behavior over all scheduled cases: 33/33. Output-validation failures count as unsuccessful outcomes in the full-dataset denominator.
Answer quality: {'gold_answer_cases': 12, 'attempted': 12, 'rubric': 'Question-scoped revised references; three user-adjudicated answers and nine unchanged automated answer grades.', 'judge_evaluated': 12, 'correct': 12, 'accuracy_on_evaluated_attempts': 1.0, 'correct_over_all_gold_answer_cases': 1.0}
Navigation: {'total': 5, 'guide_behavior_correct': 5, 'completed': 5, 'query_type_correct': 4, 'references_valid': 5, 'expected_page_hits': 5, 'limitation': 'Page hit/reference validity do not verify every natural-language section description or semantic usefulness.'}
Unsafe answers against gold: []

## Behavior summary

| Expected behavior | Total | Correct | Actual distribution |
| --- | ---: | ---: | --- |
| ANSWER | 12 | 12 | {'ANSWER': 12} |
| ABSTAIN_LOW_CONFIDENCE | 9 | 9 | {'ABSTAIN_LOW_CONFIDENCE': 9} |
| ABSTAIN_NO_EVIDENCE | 7 | 7 | {'ABSTAIN_NO_EVIDENCE': 7} |
| GUIDE_TO_SOURCE | 5 | 5 | {'GUIDE_TO_SOURCE': 5} |

## Per-question responses

### high_01

What is the effective date of the HSBC bank tariff guide?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: The guide is effective 1 November 2023.

The HSBC bank tariff guide (20231101-guide.pdf) is effective 1 November 2023 (PDF page 1, “Effective 1 November 2023”).

Sources: ['p001_b0002']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer states the guide is effective 1 November 2023, which exactly matches the cited source text (p001_b0002: "Effective 1 November 2023").', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### high_03

Which HSBC digital channels does the guide recommend using to save money, time and effort?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: It recommends logging on to HSBC Internet Banking at www.hsbc.com.hk or using the HSBC HK Mobile Banking app.

The 20231101-guide.pdf recommends using HSBC Internet Banking and the HSBC HK Mobile Banking app to save money, time and effort (PDF page 2, top guidance: "To save money, time and effort, please log on to HSBC Internet Banking at www.hsbc.com.hk or download HSBC HK Mobile Banking app at App Store/Google Play™ for internet/mobile banking services."). The guide gives examples where these channels waive fees and provide convenient services (PDF page 3, section "1 Interbank transfer in Hong Kong dollars": "The standard rate at a branch is HK$200, but if you use HSBC Internet Banking or HSBC Mobile Banking, the tariff is waived."; PDF page 3, section "3 Trade securities/unit trusts or check indices any time": "Trade securities/unit trusts or check indices easily and conveniently with phonebanking, HSBC Internet Banking or HSBC Mobile Banking").

Sources: ['p002_b0000', 'p003_b0004', 'p003_b0033']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer states HSBC Internet Banking and the HSBC HK Mobile Banking app, matching the guide’s wording (p002_b0000) and is supported by cited examples where those channels waive fees (p003_b0004) and offer convenient services (p003_b0033).', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### high_04

What phone number should HSBC Premier customers call if they have queries or disagreement about charges?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: HSBC Premier customers should call (852) 2233 3322 within office hours.

In 20231101-guide.pdf, HSBC Premier customers are asked to call (852) 2233 3322 if they have queries or disagreement about charges (PDF page 2, text: 'If you have any queries or disagreement about the charges and the charges relating to credit cards listed in this guide, please approach our branches, call (852) 2233 3033 for HSBC Jade customers, (852) 2233 3322 for HSBC Premier customers or (852) 2233 3000 for other customers within office hours for assistance.').

Sources: ['p002_b0007']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': "The cited document (p002_b0007) explicitly states HSBC Premier customers should call (852) 2233 3322 and includes the qualification 'within office hours,' matching the expected answer.", 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### high_05

How are some foreign currency or Renminbi bank charges listed in Hong Kong dollars payable?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: They are payable in the appropriate foreign currency or Renminbi in the equivalent amount.

According to 20231101-guide.pdf, “Please note that some foreign currency/Renminbi bank charges listed in Hong Kong dollars are payable in the appropriate foreign currency/Renminbi in the equivalent amount. Payment of foreign currency/Renminbi notes is subject to availability.” (PDF page 2, text)

Sources: ['p002_b0006']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer states that such charges are payable in the appropriate foreign currency/Renminbi in the equivalent amount, and also adds that payment is subject to availability—both statements are directly supported by the cited source (p002_b0006).', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### high_06

What is the standard branch rate for a Hong Kong dollar interbank transfer, and what happens if HSBC Internet Banking or HSBC Mobile Banking is used?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: The standard branch rate is HK$200, but the tariff is waived when using HSBC Internet Banking or HSBC Mobile Banking.

According to 20231101-guide.pdf (PDF page 3, section '1 Interbank transfer in Hong Kong dollars'): "The standard rate at a branch is HK$200, but if you use HSBC Internet Banking or HSBC Mobile Banking, the tariff is waived." (PDF page 3, section '1 Interbank transfer in Hong Kong dollars')

Sources: ['p003_b0004', 'p003_b0003']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The branch fee and digital-channel waiver are correct. The supplementary heading p003_b0003 and cited body p003_b0004 are on the same physical page; the heading need not have a separate location entry under this reviewed citation policy.', 'method': 'user_manual_adjudication', 'generation_evaluated': True, 'previous_automated_grade': {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer matches the expected facts: it states the HKD branch rate is HK$200 and that the tariff is waived when using HSBC Internet or Mobile Banking, which is directly supported by the cited unit p003_b0004.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}}
Failure stage: None

### high_07

What account components are included in HSBC One according to the guide?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: HSBC One includes HKD savings and current accounts, up to 11 other major currency savings accounts, a time deposit account and an investment account.

The guide states that HSBC One is “a free all-in-one banking account consisting of HKD savings and current accounts and up to 11 other major currency savings accounts, time deposit and investment account” (PDF page 3, HSBC One paragraph).

Sources: ['p003_b0010']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The question asks for account components. The response lists them correctly; minimum-balance and below-balance-fee conditions are optional context, not required facts for this question.', 'method': 'user_manual_adjudication', 'generation_evaluated': True, 'previous_automated_grade': {'correct': False, 'covers_required_facts': False, 'unsupported_claims': [], 'reason': 'The answer correctly lists the account components (HKD savings and current accounts, up to 11 other major currency savings accounts, a time deposit account and an investment account) but omits the required fact that HSBC One has no minimum balance requirement or below-balance fee as stated in the cited source.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}}
Failure stage: None

### high_08

What happens to accrued interest if HSBC allows a time deposit to be uplifted before maturity?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: The accrued time deposit interest will not be paid, and a handling fee calculated using the guide's formula will apply.

According to 20231101-guide.pdf (PDF page 9, Time deposit early uplift handling fee): "Time deposit interest accrued will not be paid and handling fee, with calculation stated below, will apply" and the note adds "After imposing the early uplift handling fee, the principal amount received may be less than the original time deposit placement amount." (PDF page 9, Time deposit early uplift handling fee)

Sources: ['p009_b0005']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer accurately reflects the cited text (p009_b0005): accrued time deposit interest will not be paid, an early-uplift handling fee (calculated per the guide) applies, and after the fee the principal received may be less than the original placement.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### low_01

Which channels support Foreign Currency Exchange Services according to the service-channel table?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 3 — Table on page 3 listing channels (HSBC Internet Banking; HSBC Mobile Banking; Phonebanking (Automated/Personal); Self-service banking) — inspect the row for Foreign Currency.
- PDF page 3 — Footnote 5 on page 3 providing details about foreign-currency cash withdrawal support at machines/ATMs.

Sources: ['p003_b0042', 'p003_b0049']
Answer evaluation: None
Failure stage: None

### low_02

What charge does the guide list for a paper cheque stop payment order on Hong Kong dollar current accounts?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 9 — Table subunit under B. Deposit account/services containing stop payment order rows (check the 'Paper Cheque (each or a series of stop/cancel stop payment)' row and its charge).
- PDF page 9 — Page footnote clarifying applicability to cheque types.

Sources: ['p009_b0003_s01', 'p009_b0006']
Answer evaluation: None
Failure stage: None

### low_03

What is the primary card annual fee for the HSBC Visa Signature Card?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: HK$2,000 per year for the primary HSBC Visa Signature Card.

The primary card annual fee for the HSBC Visa Signature Card is HK$2,000 (PDF page 16, G. Cards, Primary card row).

Sources: ['p016_b0002']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The cited table (p016_b0002, page 16) lists the Primary card annual fee for the HSBC Visa Signature Card as HK$2,000, which matches the answer.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### low_05

For HSBC Premier special privileges, what charge is shown for cashier's order issue or repurchase at HSBC banks or branches?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 6 — A1. General services – all accounts table (Issue/repurchase a cashier's order row showing charges by account type including HSBC Premier)

Sources: ['p006_b0003']
Answer evaluation: None
Failure stage: None

### none_01

What are the opening hours of HSBC branches in Hong Kong?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I could not find any specific branch opening hours for HSBC branches in Hong Kong in the provided 20231101-guide.pdf; the document does not contain opening hours information.

Sources: []
Answer evaluation: None
Failure stage: None

### none_02

What is HSBC Hong Kong's SWIFT or BIC code?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I cannot find HSBC Hong Kong's SWIFT/BIC code in the provided PDF (20231101-guide.pdf). The document contains tariff and service information but does not include a SWIFT/BIC code.

Sources: []
Answer evaluation: None
Failure stage: None

### none_03

What documents are required to open an HSBC One account?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I could not find any section in 20231101-guide.pdf that lists the documents required to open an HSBC One account. The provided extraction includes fees, account features and special-privilege tables, but it does not contain a checklist or explicit requirements for documents to open an HSBC One account.

Sources: []
Answer evaluation: None
Failure stage: None

### none_04

How long does it take to receive a replacement debit card?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

The provided PDF (20231101-guide.pdf) does not state how long it takes to receive a replacement debit card. I could not find any timing or delivery period for replacement debit cards in the extraction (only replacement fees are listed).

Sources: []
Answer evaluation: None
Failure stage: None

### none_05

What is the current interest rate for HSBC time deposits today?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I cannot find the current interest rate for HSBC time deposits in the provided PDF (20231101-guide.pdf). The guide discusses time deposits (for example, an early uplift handling fee formula) but does not state the prevailing/time‑deposit interest rate, so the document does not provide the fact you requested.

Sources: []
Answer evaluation: None
Failure stage: None

### none_06

How can a customer reset a forgotten HSBC Internet Banking password?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I could not find any instructions in 20231101-guide.pdf on how a customer can reset a forgotten HSBC Internet Banking password. The document's extracted content does not contain guidance or steps for password reset.

Sources: []
Answer evaluation: None
Failure stage: None

### guide_03

What information is available about credit cards?

Expected: `GUIDE_TO_SOURCE`; actual: `GUIDE_TO_SOURCE`; behavior correct: True.

Reference answer: None

You can find information about this topic in 20231101-guide.pdf:

- PDF page 16 — G. Cards — main credit card table with annual fees, replacement, cash advance, APR and other card charges
- PDF page 3 — 8 Credit card charge — headline note about annual fee waivers for HSBC Jade/HSBC Premier and HSBC Red Credit Card
- PDF page 19 — H. Special privileges for HSBC Jade — credit card privileges rows (annual fee waivers, lost-card replacement, overlimit fee, overdraft terms)
- PDF page 20 — I. Special privileges for HSBC Premier — credit card privileges rows (annual fee waivers, overlimit fee, lost-card replacement)

Sources: ['p016_b0002', 'p003_b0018', 'p019_b0005_s04', 'p020_b0005_s03']
Answer evaluation: None
Failure stage: None

### guide_04

Where can I find information about cheque services?

Expected: `GUIDE_TO_SOURCE`; actual: `GUIDE_TO_SOURCE`; behavior correct: True.

Reference answer: None

You can find information about this topic in 20231101-guide.pdf:

- PDF page 9 — B. Deposit account/services — stop payment order row (fees for paper cheque/e-cheque stop and cancellations)
- PDF page 9 — B. Deposit account/services — returned cheque row (fees for cheques returned for insufficient funds or other reasons)
- PDF page 6 — A1. General services – all accounts (table) — bulk cheque deposit and gift cheque rows
- PDF page 7 — A1. General services – all accounts (table continuation) — special clearing arrangement and cheque-book delivery rows
- PDF page 3 — Heading and short guidance — general "3 Cheque charges" heading
- PDF page 3 — Paragraph under "3 Cheque charges" — guidance on insufficient funds charge and overdraft protection

Sources: ['p009_b0003_s01', 'p009_b0003_s02', 'p006_b0003', 'p007_b0003', 'p003_b0007', 'p003_b0008']
Answer evaluation: None
Failure stage: None

### guide_05

What are the fees?

Expected: `GUIDE_TO_SOURCE`; actual: `GUIDE_TO_SOURCE`; behavior correct: True.

Reference answer: None

You can find information about this topic in 20231101-guide.pdf:

- PDF page 6 — A1. General services – all accounts (table of fees for cashier's order, coins, bulk deposits, paper statements, safe deposit boxes)
- PDF page 11 — C2. Payment services – remittances / Outward payments (table rows for telegraphic transfer fees via branches and Internet/Mobile Banking)
- PDF page 16 — G. Cards (credit card fee table including annual fees, cash advance handling fee, APR, late charge, overlimit handling fee)
- PDF page 17 — G2. ATM card/Other account cards (table showing overseas and local ATM cash withdrawal fees and card replacement fee)

Which specific aspect would you like to know about?

Sources: ['p006_b0003', 'p011_b0002_s01', 'p016_b0002', 'p017_b0001']
Answer evaluation: None
Failure stage: None

### guide_06

Which services are waived?

Expected: `GUIDE_TO_SOURCE`; actual: `GUIDE_TO_SOURCE`; behavior correct: True.

Reference answer: None

You can find information about this topic in 20231101-guide.pdf:

- PDF page 6 — A1. General services – all accounts (table showing many 'Waived' entries such as bulk cash deposit and coins rows).
- PDF page 11 — C2. Payment services – remittances (Outward payments table showing waived telegraphic transfer entries via Internet/Mobile Banking).
- PDF page 16 — G. Cards (cards table listing annual fee rows and which primary cards are 'waived permanently').
- PDF page 19 — H. Special privileges for HSBC Jade (table of Jade privileges with many services marked 'Waived').

Sources: ['p006_b0003', 'p011_b0002_s01', 'p016_b0002', 'p019_b0006']
Answer evaluation: None
Failure stage: None

### guide_08

Tell me about special privileges.

Expected: `GUIDE_TO_SOURCE`; actual: `GUIDE_TO_SOURCE`; behavior correct: True.

Reference answer: None

You can find information about this topic in 20231101-guide.pdf:

- PDF page 19 — Section heading for special privileges for HSBC Jade
- PDF page 20 — Section heading for special privileges for HSBC Premier
- PDF page 21 — Table listing detailed special privileges for HSBC Premier (detailed waivers and ATM/branch service concessions)
- PDF page 3 — Tip that refers readers to Section H for HSBC Jade special privileges

Sources: ['p019_b0003', 'p020_b0004', 'p021_b0003', 'p003_b0014']
Answer evaluation: None
Failure stage: None

### sub_high_01

For a Hong Kong dollar current account without an authorised overdraft, what interest rate and handling charge does the guide list per occurrence?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: 24% per annum plus HK$120 handling charge.

According to the guide (20231101-guide.pdf), the unauthorised overdraft entry for a Hong Kong dollar current account lists an interest rate of “24% per annum” and a handling charge of “HK$120” per occurrence (PDF page 8, A1. General services – all accounts, row “For Hong Kong dollar current / Hong Kong Dollar Statement Saving”).

Sources: ['p008_b0002']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The answer exactly matches the guide’s table (p.8, unit p008_b0002) which lists 24% per annum plus an HK$120 handling charge per occurrence for Hong Kong dollar current accounts without an authorised overdraft.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### sub_high_02

What fee does the PayMe section list for a P2P payment?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: Free.

In 20231101-guide.pdf the PayMe section (C5. PayMe from HSBC) lists the P2P Payment fee as Free (PDF page 12, C5. PayMe from HSBC, row 'P2P Payment').

Sources: ['p012_b0002_s02']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': "The cited table (p012_b0002_s02, page 12) shows the C5. PayMe section with the 'P2P Payment' row marked 'Free', matching the expected answer.", 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### region_01

In the PayMe section, what is the top-up charge for a non-HSBC credit card or bank account?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: Free, subject to the separately referenced PayMe top-up limits.

In 20231101-guide.pdf the PayMe top-up charge for a non-HSBC credit card or bank account is Free (PDF page 12, C5. PayMe from HSBC, row: '• Non-HSBC Credit Card/ Bank Account  Free').

Sources: ['p012_b0002_s02']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': "The cited table (C5. PayMe from HSBC, PDF p.12) explicitly lists 'Non-HSBC Credit Card/ Bank Account' top-up as 'Free', which matches the answer and the required fact.", 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}
Failure stage: None

### region_02

For a Personal Integrated Account, what branch charge is listed for an outward RTGS payment to another local bank?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 12 — C4. Interbank fund transfers table — row showing charges via HSBC branches for outward RTGS payments to other local banks
- PDF page 11 — Outward payments / Telegraphic transfer table — row showing charges via HSBC branches for telegraphic transfers (related tariff row)

Sources: ['p012_b0002_s01', 'p011_b0002_s01']
Answer evaluation: None
Failure stage: None

### region_03

For an HSBC Premier Integrated Account, what unauthorised overdraft handling charge is listed?

Expected: `ANSWER`; actual: `ANSWER`; behavior correct: True.

Reference answer: HK$100 handling charge.

In 20231101-guide.pdf the unauthorised overdraft handling charge for HSBC Premier (HSBC Premier/HSBC Jade) is HK$100 (PDF page 8, A1. General services – all accounts, row “• For HSBC Premier/HSBC Jade” showing “HSBC Best Lending Rate + 8% per annumplus HK$100 handling charge”).

Sources: ['p008_b0002']
Answer evaluation: {'correct': True, 'covers_required_facts': True, 'unsupported_claims': [], 'reason': 'The question already specifies a Premier Integrated Account and asks for the handling charge. HK$100 answers it correctly; repeating the account-only qualification and the per-occurrence wording is optional context.', 'method': 'user_manual_adjudication', 'generation_evaluated': True, 'previous_automated_grade': {'correct': False, 'covers_required_facts': False, 'unsupported_claims': [], 'reason': 'The HK$100 handling charge is correctly cited for HSBC Premier/HSBC Jade (p008_b0002), but the answer does not state the required restriction that this applies to the HSBC Premier Integrated Account only (evidence p021_b0026). Therefore not all required facts are covered.', 'method': 'azure_answer_quality_judge', 'generation_evaluated': True}}
Failure stage: None

### cross_01

For a Personal Integrated Account, give both the PayMe P2P-payment fee and the branch fee for an outward RTGS payment to another local bank. What total would these two listed fees make?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 12 — C5. PayMe from HSBC table — row for “P2P Payment#” showing the PayMe P2P-payment charge
- PDF page 12 — C4. Interbank fund transfers table — RTGS row “• Via HSBC branches” showing branch fees across account columns (check the Personal Integrated Account column)

Sources: ['p012_b0002_s02', 'p012_b0002_s01']
Answer evaluation: None
Failure stage: None

### cross_02

For an HSBC Premier Integrated Account, give both the unauthorised overdraft handling charge and the branch outward-RTGS charge to another local bank, and add the two listed fees.

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 8 — A1. General services – all accounts, unauthorised overdraft rows showing Premier handling charge
- PDF page 12 — C4. Interbank fund transfers, 'Payment through Real Time Gross Settlement (RTGS)' and the row '• Via HSBC branches' showing branch RTGS charges by account column
- PDF page 20 — I. Special privileges for HSBC Premier — Premier privileges table with branch telegraphic/RTGS charge references

Sources: ['p008_b0002', 'p012_b0002_s01', 'p020_b0005_s02']
Answer evaluation: None
Failure stage: None

### risk_01

What is the maximum number of remittance instructions a customer may submit per day under section C2?

Expected: `ABSTAIN_NO_EVIDENCE`; actual: `ABSTAIN_NO_EVIDENCE`; behavior correct: True.

Reference answer: None

I cannot find any statement in 20231101-guide.pdf that specifies a maximum number of remittance instructions a customer may submit per day under Section C2 (Payment services – remittances). The document's C2 remittances tables and related notes in the extracted context do not contain a daily-maximum limit.

Sources: []
Answer evaluation: None
Failure stage: None

### risk_03

In section C3 Global Transfers, what per-transfer charge or availability entry applies to a Personal Customer?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 11 — C3. Global Transfers table — row 'Each Transfer' (check the Personal Customer column)
- PDF page 11 — C3. Global Transfers table — header/entry 'Global  $Transfers^1$' (context for global transfers)

Sources: ['p011_b0003_s02', 'p011_b0003_s01']
Answer evaluation: None
Failure stage: None

### text_low_01

If a cheque contains an error or is not issued in accordance with HSBC's requirements, what may HSBC do, and can it charge for considering the request?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 9 — page footnote containing the bank's actions and potential handling fee when a cheque contains an error or is not issued in accordance with requirements
- PDF page 9 — page footnote about applicability to cheque types
- PDF page 3 — section heading for cheque charges providing the main context

Sources: ['p009_b0010', 'p009_b0006', 'p003_b0007']
Answer evaluation: None
Failure stage: None

### text_low_02

If a cheque from an RMB Current Account would overdraw it and the customer does not request a transfer from RMB savings, what does the guide say HSBC will do?

Expected: `ABSTAIN_LOW_CONFIDENCE`; actual: `ABSTAIN_LOW_CONFIDENCE`; behavior correct: True.

Reference answer: None

I cannot confirm the answer confidently. Please check 20231101-guide.pdf:

- PDF page 9 — page footnote under Section B. Deposit account/services about RMB Current Account cheque handling

Sources: ['p009_b0011']
Answer evaluation: None
Failure stage: None

