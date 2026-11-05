import random

passwords = [
    "Digital@F0r3nsics",
    "plain",
    "Encrypt10n@Key",
    "member",
    "Security@Audit2023",
    "regular",
    "Hack3r@D3fense",
    "ordinary",
    "Threat@Intel",
    "usual",
]
criteria = {
    "min_length": 8,
    "require_digits": True,
    "require_upper": True,
    "require_special": True,
}
forbidden_passwords = {"plain", "member", "regular", "ordinary", "usual", "user"}

idxs = [random.randrange(len(passwords)) for p in range(3)]
passwords += [passwords[i] for i in idxs]


def rate(pwd, all_pwds):
    min_len = criteria["min_length"]
    if pwd in forbidden_passwords or len(pwd) < min_len:
        return "Forbidden"

    has_digit = any(c.isdigit() for c in pwd)
    has_upper = any(c.isupper() for c in pwd)
    has_lower = any(c.islower() for c in pwd)
    has_special = any(not c.isalnum() for c in pwd)
    score = sum([has_digit, has_upper, has_lower, has_special])

    if has_digit and has_upper and has_special and len(pwd) >= min_len:
        if len(pwd) >= min_len + 4 and all_pwds.count(pwd) == 1:
            return "Very strong"
        return "Strong"

    if len(pwd) >= min_len and 0 < score < 4:
        return "Medium"

    return "Weak"


print(f"{'Password':<22}{'Length':<8}{'Rating':<12}")
for pwd in passwords:
    print(f"{pwd:<22}{len(pwd):<8}{rate(pwd, passwords):<12}")
