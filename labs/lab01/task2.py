users = {
    "cloud_architect": {
        "role": "cloud_security",
        "clearance": 4,
        "department": "Cloud",
        "active": True,
    },
    "devops_engineer": {
        "role": "devops",
        "clearance": 3,
        "department": "DevOps",
        "active": True,
    },
    "qa_tester": {
        "role": "quality_assurance",
        "clearance": 2,
        "department": "QA",
        "active": True,
    },
    "partner_access": {
        "role": "partner",
        "clearance": 2,
        "department": "Partnership",
        "active": True,
    },
    "migrated_user": {
        "role": "migrated",
        "clearance": 1,
        "department": "Migration",
        "active": False,
    },
}
resources = [
    ("cloud_configs", 4),
    ("deployment_pipelines", 3),
    ("test_environments", 2),
    ("partner_apis", 2),
    ("infrastructure_code", 4),
    ("shared_resources", 1),
    ("container_registry", 3),
    ("secrets_vault", 4),
    ("build_artifacts", 2),
    ("public_endpoints", 1),
]
security_levels = ("Development", "Staging", "Production", "Critical Infrastructure")
blocked_users = {"migrated_user", "container_breach", "pipeline_compromise"}


def print_resources(resources, security_levels):
    for resource, level in resources:
        print(f"* {resource}: {security_levels[level - 1]}")


def check_access(username, users, blocked_users, level):
    if username not in users:
        return f"DENY ({username} not found)"
    if username in blocked_users:
        return f"DENY ({username} is blocked)"
    if not users[username]["active"]:
        return f"DENY ({username} is inactive)"
    if users[username]["clearance"] >= level:
        return "ALLOW"
    else:
        return "DENY (Insufficient clearance)"


def results(users, resources, security_levels, blocked_users):
    print_resources(resources, security_levels)
    for username in users:
        for resource, level in resources:
            decision = check_access(username, users, blocked_users, level)
            print(f"{username} - {resource} -> {decision}")


results(users, resources, security_levels, blocked_users)
