"""Readable names for HMDA codes and model features (from the FFIEC LAR data dictionary)."""

CODE_LABELS = {
    "loan_type": {"1": "Conventional", "2": "FHA", "3": "VA", "4": "USDA"},
    "loan_purpose": {"1": "Home purchase", "2": "Home improvement", "31": "Refinance", "32": "Cash-out refinance",
                     "4": "Other purpose", "5": "Not applicable"},
    "lien_status": {"1": "First lien", "2": "Second lien"},
    "occupancy_type": {"1": "Primary residence", "2": "Second home", "3": "Investment property"},
    "construction_method": {"1": "Site-built", "2": "Manufactured home"},
    "aus_1": {"1": "Desktop Underwriter", "2": "Loan Product Advisor", "3": "TOTAL Scorecard", "4": "GUS",
              "5": "Other AUS", "6": "No AUS used", "7": "Internal AUS"},
    "applicant_credit_score_type": {"1": "Equifax Beacon 5.0", "2": "Experian Fair Isaac", "3": "FICO Classic 04",
                                    "4": "FICO Classic 98", "5": "VantageScore 2.0", "6": "VantageScore 3.0",
                                    "7": "More than one model", "8": "Other model", "9": "Not applicable"},
    "submission_of_application": {"1": "Direct to lender", "2": "Through a broker"},
    "open_end_line_of_credit": {"1": "Yes", "2": "No"},
    "interest_only_payment": {"1": "Yes", "2": "No"},
    "balloon_payment": {"1": "Yes", "2": "No"},
    "business_or_commercial_purpose": {"1": "Yes", "2": "No"},
    "reverse_mortgage": {"1": "Yes", "2": "No"},
}

COUNTY_NAMES = {"25001": "Barnstable", "25003": "Berkshire", "25005": "Bristol", "25007": "Dukes", "25009": "Essex",
                "25011": "Franklin", "25013": "Hampden", "25015": "Hampshire", "25017": "Middlesex",
                "25019": "Nantucket", "25021": "Norfolk", "25023": "Plymouth", "25025": "Suffolk",
                "25027": "Worcester"}

REASONS = {"1": "Debt-to-income ratio", "2": "Employment history", "3": "Credit history", "4": "Collateral",
           "5": "Insufficient cash", "6": "Unverifiable information", "7": "Incomplete application",
           "8": "Mortgage insurance denied", "9": "Other"}

FEATURE_LABELS = {
    "dti_num": "Debt-to-income", "lei": "Lender", "loan_purpose": "Loan purpose",
    "loan_to_value_ratio": "Combined loan-to-value", "aus_1": "Underwriting system",
    "log_property_value": "Property value", "log_lender_volume": "Lender size",
    "loan_to_income": "Loan-to-income", "has_coapplicant": "Co-applicant", "log_loan_amount": "Loan amount",
    "applicant_credit_score_type": "Credit-score model", "log_income": "Income",
    "interest_only_payment": "Interest-only", "tract_to_msa_income_percentage": "Neighbourhood income",
    "loan_type": "Loan type", "lien_status": "Lien position", "occupancy_type": "Occupancy",
    "open_end_line_of_credit": "Credit line (HELOC)", "co_applicant_credit_score_type": "Co-applicant credit model",
    "loan_term": "Loan term", "total_units": "Units", "county_code": "County",
    "submission_of_application": "Submission channel", "above_conforming": "Jumbo loan",
    "miss_income": "Income not reported", "miss_tract": "Census tract unknown", "exempt_reporter": "Small exempt lender",
    "construction_method": "Construction", "business_or_commercial_purpose": "Business purpose",
    "reverse_mortgage": "Reverse mortgage", "balloon_payment": "Balloon payment",
    "ffiec_msa_md_median_family_income": "Metro median income", "tract_population": "Tract population",
    "tract_owner_occupied_units": "Tract owner-occupied units", "tract_one_to_four_family_homes": "Tract 1–4 family homes",
    "tract_median_age_of_housing_units": "Tract housing age",
}
