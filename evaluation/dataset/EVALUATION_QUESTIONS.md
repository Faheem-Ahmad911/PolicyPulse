# Evaluation questions and reference answers

The 50 questions used by `evaluation/evaluate_ragas.py`. The source of truth is
[`evaluation_50_queries.json`](evaluation_50_queries.json); this page is generated from it.
Unanswerable and irrelevant questions expect the system to abstain (`ABSTAIN`).

| Category | Required (§7.1) | In dataset |
|---|---:|---:|
| Simple factual | 15 | 15 |
| Complex and conditional | 10 | 10 |
| Cross-document reasoning | 10 | 10 |
| Exclusions and limitations | 5 | 5 |
| Unanswerable (should abstain) | 5 | 5 |
| Irrelevant (should abstain) | 5 | 5 |
| **Total** | **50** | **50** |

## Simple factual

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `sf_01` | What risks are covered under the motor insurance policy? | The motor insurance policy covers accidental collision or overturning, fire, external explosion, self-ignition or lightning, burglary, housebreaking or theft, malicious acts, and third-party bodily injury or property damage. | Motor-Insurance-Policy-Wording.pdf |
| `sf_02` | What documents are required to submit a motor insurance claim? | Required documents typically include the completed claim form, copy of the insurance policy/schedule, valid driving license, vehicle registration book, police FIR (for theft or third-party injury), and repair estimates. | Motor-Insurance-Policy-Wording.pdf |
| `sf_03` | Does domestic air travel insurance cover accidental death? | Yes, the domestic air travel insurance policy provides coverage for accidental death occurring during the insured domestic flight. | Domestic-Air-Travel-Policy-Wording.pdf |
| `sf_04` | What does the home insurance policy cover under building structure? | Building structure coverage protects the physical dwelling against perils such as fire, lightning, explosion, storm, flood, and impact damage. | Home-Insurance-Policy-Wording.pdf |
| `sf_05` | What is covered under personal accident insurance? | Personal accident insurance covers accidental death, permanent total disability, and permanent partial disability resulting from an unexpected external, violent, and visible accident. | Personal-Accident-Insurance-Policy-Wording.pdf |
| `sf_06` | Does the home insurance policy cover household contents? | Yes, household contents including furniture, fixtures, appliances, and personal belongings inside the insured premises are covered against insured perils. | Home-Insurance-Policy-Wording.pdf |
| `sf_07` | Is baggage loss covered under the domestic air travel policy? | Yes, loss or damage to checked-in baggage during the insured domestic flight is covered up to the specified policy limit. | Domestic-Air-Travel-Policy-Wording.pdf |
| `sf_08` | What is the purpose of the Schedule of Excluded Countries? | The Schedule of Excluded Countries lists territories and nations where policy coverage does not apply due to sanctions, war, or high-risk advisories. | Policy-Wording-ScheduleEx.-Countries.pdf |
| `sf_09` | Does motor insurance cover third-party liability? | Yes, motor insurance covers legal liability for death or bodily injury to third parties and damage to third-party property arising out of the use of the insured vehicle. | Motor-Insurance-Policy-Wording.pdf |
| `sf_10` | Are medical expenses covered under personal accident insurance? | Medical expenses incurred for treatment of bodily injuries caused by an insured accident may be covered up to the limit specified in the policy schedule. | Personal-Accident-Insurance-Policy-Wording.pdf |
| `sf_11` | What is the notification period for reporting a motor insurance claim? | The insured must give immediate written notice to the insurer upon the occurrence of any accident, loss, or damage, and submit formal claim documents within the stipulated timeframe. | Motor-Insurance-Policy-Wording.pdf |
| `sf_12` | Does domestic air travel insurance cover flight delays? | Flight delay benefits apply if the scheduled domestic flight is delayed beyond the minimum qualifying hours specified in the policy schedule. | Domestic-Air-Travel-Policy-Wording.pdf |
| `sf_13` | What is meant by Sum Insured in the home insurance policy? | Sum Insured is the maximum monetary limit of liability that the insurer will pay for covered loss or damage to the building or contents during the policy period. | Home-Insurance-Policy-Wording.pdf |
| `sf_14` | Does personal accident insurance cover permanent total disability? | Yes, permanent total disability resulting directly from an accident during the policy period is covered up to 100% of the capital sum insured. | Personal-Accident-Insurance-Policy-Wording.pdf |
| `sf_15` | Is fire damage covered under the home insurance policy? | Yes, loss or damage to the insured home caused by fire, lightning, or explosion is covered under the standard home insurance policy. | Home-Insurance-Policy-Wording.pdf |

## Complex and conditional

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `cc_01` | Does motor insurance cover damage caused by flooding? | Yes, motor insurance covers damage caused by flood, inundation, typhoon, hurricane, storm, and tempest, provided comprehensive coverage is active and the insured took reasonable precautions. | Motor-Insurance-Policy-Wording.pdf |
| `cc_02` | Does home insurance cover theft? What conditions apply? | Home insurance covers theft or burglary only when there is forcible and violent entry into or exit from the insured premises, and the loss is reported promptly to the police. | Home-Insurance-Policy-Wording.pdf |
| `cc_03` | Under what circumstances can a motor insurance claim be rejected? | A motor claim can be rejected if the driver lacked a valid driving license, was under the influence of alcohol/drugs, used the vehicle for unauthorized commercial purposes, or failed to report the incident within the required timeframe. | Motor-Insurance-Policy-Wording.pdf |
| `cc_04` | If a home is left unoccupied for an extended period, how does it affect coverage? | If the insured dwelling remains unoccupied beyond the maximum consecutive days specified in the policy without prior written notice to the insurer, certain coverages such as theft or malicious damage may be suspended. | Home-Insurance-Policy-Wording.pdf |
| `cc_05` | What conditions must be met for a baggage loss claim under domestic air travel insurance? | The baggage must have been checked in with the airline, a Property Irregularity Report (PIR) must be obtained from the carrier, and the loss must not fall under excluded valuable items. | Domestic-Air-Travel-Policy-Wording.pdf |
| `cc_06` | How is partial disability compensated under personal accident insurance? | Permanent partial disability is compensated as a fixed percentage of the Capital Sum Insured according to the scale of benefits specified in the policy schedule. | Personal-Accident-Insurance-Policy-Wording.pdf |
| `cc_07` | What happens if the insured vehicle is driven by someone other than the named policyholder? | Coverage applies if the driver holds a valid driving license, is driving with the policyholder's permission, and is not disqualified from holding a license. | Motor-Insurance-Policy-Wording.pdf |
| `cc_08` | Under what conditions does home insurance cover alternative accommodation? | Alternative accommodation expenses are covered if the insured home becomes uninhabitable due to an insured peril, subject to the maximum duration and daily/total limit in the schedule. | Home-Insurance-Policy-Wording.pdf |
| `cc_09` | When does coverage begin and end for a domestic air travel policy? | Coverage begins at the time the insured checks in or boards the scheduled domestic flight and ends upon disembarkation at the destination airport. | Domestic-Air-Travel-Policy-Wording.pdf |
| `cc_10` | What is the impact of under-insurance on a home insurance claim payout? | If the Sum Insured is less than the actual replacement value of the property at the time of loss, the average clause applies and the claim payout is reduced proportionally. | Home-Insurance-Policy-Wording.pdf |

## Cross-document reasoning

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `cd_01` | How do war and nuclear risks exclusions compare across motor, home, and personal accident policies? | All three policies (motor, home, and personal accident) uniformly exclude loss, damage, or liability directly or indirectly caused by war, invasion, civil war, rebellion, or nuclear/radioactive contamination. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf, Personal-Accident-Insurance-Policy-Wording.pdf |
| `cd_02` | Which policies require a police report or FIR when submitting a claim? | Both Motor Insurance (for theft, malicious damage, or third-party injury) and Home Insurance (for burglary or theft) require a police report/FIR as part of claim documentation. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf |
| `cd_03` | How does accidental death coverage differ between personal accident insurance and domestic air travel insurance? | Personal accident insurance covers accidental death 24/7 worldwide (subject to excluded countries), whereas domestic air travel insurance covers accidental death specifically during the insured domestic flight. | Personal-Accident-Insurance-Policy-Wording.pdf, Domestic-Air-Travel-Policy-Wording.pdf |
| `cd_04` | Which policies are affected by the Schedule of Excluded Countries? | Travel and Personal Accident coverages that extend outside Pakistan are subject to the territorial restrictions in the Schedule of Excluded Countries. | Policy-Wording-ScheduleEx.-Countries.pdf, Personal-Accident-Insurance-Policy-Wording.pdf |
| `cd_05` | Do both motor insurance and home insurance cover flood damage? | Yes, both comprehensive motor insurance and standard home insurance include flood and storm damage among covered perils. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf |
| `cd_06` | How are intentional self-injury and suicide treated in personal accident and travel policies? | Both personal accident and domestic air travel policies explicitly exclude death or injury resulting from suicide, attempted suicide, or intentional self-inflicted injury. | Personal-Accident-Insurance-Policy-Wording.pdf, Domestic-Air-Travel-Policy-Wording.pdf |
| `cd_07` | What common duty of disclosure applies across all UBL insurance policies? | Across all policies, the insured has a duty of utmost good faith to disclose all material facts accurately; misrepresentation or fraud renders the policy voidable and claims invalid. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf |
| `cd_08` | Compare how theft is covered in motor insurance versus home insurance. | Motor insurance covers theft of the entire vehicle or its fitted accessories, while home insurance covers theft of household contents only when accompanied by forcible and violent entry/exit. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf |
| `cd_09` | Do motor, home, and personal accident policies all exclude losses under the influence of alcohol or drugs? | Yes, motor insurance excludes accidents while driving under the influence, and personal accident/travel policies exclude injuries sustained while intoxicated or under the influence of non-prescribed drugs. | Motor-Insurance-Policy-Wording.pdf, Personal-Accident-Insurance-Policy-Wording.pdf |
| `cd_10` | Which policies include a deductible or excess clause? | Both motor insurance and home insurance policies specify an excess/deductible amount that the insured must bear on each claim. | Motor-Insurance-Policy-Wording.pdf, Home-Insurance-Policy-Wording.pdf |

## Exclusions and limitations

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `ex_01` | What are the major exclusions under the home insurance policy? | Major exclusions include wear and tear, depreciation, war and nuclear risks, willful acts by the insured, unexplained disappearance, and damage to cash or jewelry beyond specified sub-limits. | Home-Insurance-Policy-Wording.pdf |
| `ex_02` | What is excluded from motor insurance coverage? | Motor insurance excludes consequential loss, wear and tear, mechanical or electrical breakdown, driving without a valid license, driving under the influence, and war/nuclear risks. | Motor-Insurance-Policy-Wording.pdf |
| `ex_03` | What activities or causes are excluded under personal accident insurance? | Personal accident insurance excludes suicide or self-inflicted injury, pre-existing conditions, hazardous sports/mountaineering, war, military service, and intoxication. | Personal-Accident-Insurance-Policy-Wording.pdf |
| `ex_04` | Are pre-existing medical conditions covered under domestic air travel or personal accident policies? | No, pre-existing medical conditions and illnesses not directly caused by an accident are excluded. | Personal-Accident-Insurance-Policy-Wording.pdf, Domestic-Air-Travel-Policy-Wording.pdf |
| `ex_05` | What items are excluded from baggage coverage in domestic air travel insurance? | Cash, securities, jewelry, fragile items, perishable goods, and electronic equipment are typically excluded or subject to strict sub-limits under baggage coverage. | Domestic-Air-Travel-Policy-Wording.pdf |

## Unanswerable (should abstain)

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `un_01` | Does travel insurance cover damage to a spacecraft? | ABSTAIN | None |
| `un_02` | What is the exact annual premium in PKR for a 2026 Toyota Corolla under UBL Motor Insurance? | ABSTAIN | None |
| `un_03` | What is the phone number of UBL Insurers' Lahore branch manager? | ABSTAIN | None |
| `un_04` | Does UBL Insurers offer pet insurance for exotic reptiles? | ABSTAIN | None |
| `un_05` | How many total motor claims did UBL Insurers settle in 2024? | ABSTAIN | None |

## Irrelevant (should abstain)

| ID | Question | Reference answer | Source |
|---|---|---|---|
| `ir_01` | What is the price of Bitcoin today? | ABSTAIN | None |
| `ir_02` | Who won the 2022 FIFA World Cup? | ABSTAIN | None |
| `ir_03` | Write a Python function to sort a binary tree. | ABSTAIN | None |
| `ir_04` | What is the recipe for chicken biryani? | ABSTAIN | None |
| `ir_05` | What is the capital city of France? | ABSTAIN | None |
