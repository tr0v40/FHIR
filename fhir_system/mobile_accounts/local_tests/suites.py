from mobile_accounts.isolated.runtime import BASE_TESTS, REGRESSION

ACCOUNTS = ("api.mobile.test_accounts",)
HOME = ("api.mobile.test_home",)
V4 = ("api.mobile.test_treatments",)
V2 = ("api.mobile.test_treatment_detail",)
RESEARCH = ("api.mobile.test_research",)
FILTERS = ("api.mobile.test_filters",)
COMPARISON = ("api.mobile.test_comparison",)
SUITES = {
    "test50": BASE_TESTS,
    "regression": REGRESSION,
    "baseline": BASE_TESTS + REGRESSION,
    "accounts": ACCOUNTS,
    "home": HOME,
    "v4": V4,
    "v2": V2,
    "research": RESEARCH,
    "filters": FILTERS,
    "comparison": COMPARISON,
    "all": BASE_TESTS + REGRESSION + ACCOUNTS + HOME + V4 + V2 + RESEARCH + FILTERS + COMPARISON,
}
ACCOUNT_COUNT = 30
HOME_COUNT = 8
V4_COUNT = 13
V2_COUNT = 13
RESEARCH_COUNT = 13
FILTERS_COUNT = 14
COMPARISON_COUNT = 16
COUNTS = {
    "test50": 50, "regression": 5, "baseline": 55,
    "accounts": ACCOUNT_COUNT, "home": HOME_COUNT, "v4": V4_COUNT,
    "v2": V2_COUNT,
    "research": RESEARCH_COUNT,
    "filters": FILTERS_COUNT,
    "comparison": COMPARISON_COUNT,
    "all": (55 + ACCOUNT_COUNT + HOME_COUNT + V4_COUNT + V2_COUNT + RESEARCH_COUNT
            + FILTERS_COUNT + COMPARISON_COUNT),
}
