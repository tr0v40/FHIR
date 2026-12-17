from mobile_accounts.isolated.runtime import BASE_TESTS, REGRESSION

ACCOUNTS = ("api.mobile.test_accounts",)
HOME = ("api.mobile.test_home",)
SUITES = {
    "test50": BASE_TESTS,
    "regression": REGRESSION,
    "baseline": BASE_TESTS + REGRESSION,
    "accounts": ACCOUNTS,
    "home": HOME,
    "all": BASE_TESTS + REGRESSION + ACCOUNTS + HOME,
}
ACCOUNT_COUNT = 30
HOME_COUNT = 8
COUNTS = {
    "test50": 50, "regression": 5, "baseline": 55,
    "accounts": ACCOUNT_COUNT, "home": HOME_COUNT, "all": 55 + ACCOUNT_COUNT + HOME_COUNT,
}
