from dataclasses import dataclass
from typing import List


@dataclass
class Document:
    doc_id: str
    doc_type: str  # "clinical_note" or "policy"
    title: str
    content: str


MOCK_CORPUS: List[Document] = [
    Document(
        doc_id="NOTE_001",
        doc_type="clinical_note",
        title="Outpatient Progress Note - Patient P-101 (Synthetic)",
        content=(
            "PATIENT: Synthetic-P101 | AGE: 67 | DOS: 2026-10-14\n"
            "CHIEF COMPLAINT: Routine quarterly follow-up for diabetes and renal function.\n"
            "ASSESSMENT AND PLAN:\n"
            "1. Type 2 diabetes mellitus with diabetic chronic kidney disease (CKD Stage 3b). "
            "Recent eGFR is 38 mL/min/1.73m2 and urine albumin-to-creatinine ratio is 145 mg/g. "
            "Continue empagliflozin 10 mg daily and lisinopril 20 mg daily. HbA1c improved to 7.4%. "
            "Monitoring renal panel every 3 months; nephrology referral discussed if eGFR drops below 30.\n"
            "2. Essential hypertension, well-controlled on current lisinopril regimen. BP today 126/78 mmHg.\n"
            "3. History of resolved childhood asthma; no active inhalers or symptoms."
        ),
    ),
    Document(
        doc_id="NOTE_002",
        doc_type="clinical_note",
        title="Cardiology Consult - Patient P-102 (Synthetic)",
        content=(
            "PATIENT: Synthetic-P102 | AGE: 72 | DOS: 2026-10-19\n"
            "CHIEF COMPLAINT: Shortness of breath on exertion and lower extremity edema.\n"
            "ASSESSMENT AND PLAN:\n"
            "1. Chronic systolic heart failure (HFrEF), NYHA Class II. Transthoracic echocardiogram "
            "from 2026-09-28 shows LVEF of 35%. Started sacubitril-valsartan 24/26 mg BID and continued "
            "furosemide 40 mg daily. Daily weight log reviewed; patient advised to report >3 lb gain in 48 hours.\n"
            "2. Paroxysmal atrial fibrillation. Currently in normal sinus rhythm on ECG today. "
            "Continue apixaban 5 mg BID for stroke prophylaxis (CHA2DS2-VASc = 4).\n"
            "3. Rule out pulmonary hypertension — pending repeat echo; not confirmed."
        ),
    ),
    Document(
        doc_id="NOTE_003",
        doc_type="clinical_note",
        title="Pulmonology Follow-Up - Patient P-103 (Synthetic)",
        content=(
            "PATIENT: Synthetic-P103 | AGE: 64 | DOS: 2026-11-02\n"
            "CHIEF COMPLAINT: Chronic cough and mild dyspnea.\n"
            "ASSESSMENT AND PLAN:\n"
            "1. Chronic obstructive pulmonary disease (COPD) with acute exacerbation resolved last week. "
            "Spirometry confirms FEV1/FVC ratio of 0.58. Completed 5-day prednisone taper. "
            "Stepped up maintenance therapy to tiotropium-olodaterol inhaler daily. Counseled on smoking cessation.\n"
            "2. Morbid obesity with BMI 41.2 kg/m2 recorded in vitals today. Discussed structured weight "
            "management program and nutritionist referral."
        ),
    ),
    Document(
        doc_id="NOTE_004",
        doc_type="clinical_note",
        title="Primary Care Visit - Patient P-104 (Synthetic)",
        content=(
            "PATIENT: Synthetic-P104 | AGE: 59 | DOS: 2026-11-05\n"
            "CHIEF COMPLAINT: Annual wellness visit.\n"
            "ASSESSMENT AND PLAN:\n"
            "1. Problem list mentions 'major depressive disorder' from 2023, however patient reports no "
            "depressive symptoms for 18 months and is not on antidepressant therapy. No MEAT documentation "
            "supporting active management today.\n"
            "2. Prediabetes (HbA1c 6.0%). Advised lifestyle modification and repeat lab in 6 months.\n"
            "3. Mild intermittent allergic rhinitis, PRN cetirizine."
        ),
    ),
    Document(
        doc_id="POLICY_001",
        doc_type="policy",
        title="CMS-HCC Risk Adjustment MEAT Documentation Standard",
        content=(
            "POLICY SECTION 1.1 — MEAT CRITERIA FOR RISK ADJUSTMENT CODING:\n"
            "To capture an ICD-10-CM diagnosis for CMS-HCC risk adjustment, the provider's face-to-face "
            "encounter note must demonstrate MEAT: Monitored, Evaluated, Assessed, or Treated during the "
            "current date of service. Listing a diagnosis solely on a historical problem list without "
            "active MEAT evidence is NOT valid for HCC submission.\n"
            "POLICY SECTION 1.2 — UNCERTAIN DIAGNOSES IN OUTPATIENT SETTINGS:\n"
            "Outpatient coding guidelines strictly prohibit coding probable, suspected, questionable, "
            "or 'rule out' conditions as if they exist. Only confirmed diagnoses documented by the "
            "provider may be coded in outpatient encounters."
        ),
    ),
    Document(
        doc_id="POLICY_002",
        doc_type="policy",
        title="CMS-HCC v28 Diabetes & CKD Linkage Rules",
        content=(
            "POLICY SECTION 2.1 — PRESUMED CAUSAL LINKAGE ('WITH' CONVENTION):\n"
            "Under ICD-10-CM guidelines, the word 'with' implies a presumed causal relationship between "
            "diabetes mellitus and chronic kidney disease (CKD) unless the provider explicitly states "
            "they are unrelated. When both Type 2 diabetes and CKD Stage 3b are documented with MEAT, "
            "coders must assign combination code E11.22 (Type 2 diabetes mellitus with diabetic chronic "
            "kidney disease) AND an additional code N18.32 to identify CKD Stage 3b.\n"
            "POLICY SECTION 2.2 — DIABETES HIERARCHY (CMS-HCC v28):\n"
            "Diabetes with chronic complications (HCC 37) supersedes diabetes without complications (HCC 38). "
            "If both are coded in the same measurement year, only HCC 37 is credited."
        ),
    ),
    Document(
        doc_id="POLICY_003",
        doc_type="policy",
        title="Payer Audit Policy — BMI & Obesity Coding Requirements",
        content=(
            "POLICY SECTION 3.1 — BMI CODE CAPTURE:\n"
            "A BMI Z-code (such as Z68.41 for BMI 40.0-44.9) may ONLY be coded when accompanied by an "
            "associated reportable clinical diagnosis documented by the provider (e.g., morbid obesity, "
            "E66.01). A standalone BMI value in vitals without provider documentation of the clinical "
            "condition cannot be submitted for HCC risk adjustment.\n"
            "POLICY SECTION 3.2 — HUMAN-IN-THE-LOOP AUDIT THRESHOLD:\n"
            "Any AI-suggested HCC code with model confidence below 0.80 or missing explicit MEAT evidence "
            "must be routed to a certified risk adjustment coder (CRC) before payer submission."
        ),
    ),
]