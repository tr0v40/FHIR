from mobile_accounts.isolated.runtime import BASE_TESTS, REGRESSION

ACCOUNTS = ("api.mobile.test_accounts",)
SUITES = {
    "test50": BASE_TESTS,
    "regression": REGRESSION,
    "baseline": BASE_TESTS + REGRESSION,
    "accounts": ACCOUNTS,
    "all": BASE_TESTS + REGRESSION + ACCOUNTS,
}
ACCOUNT_COUNT = 30
COUNTS = {
    "test50": 50, "regression": 5, "baseline": 55,
    "accounts": ACCOUNT_COUNT, "all": 55 + ACCOUNT_COUNT,
}
