PERMISSIONS = {
    "client": frozenset({"context", "history"}),
    "pm": frozenset({"context", "history", "reports", "create_task", "submission_content"}),
    "senior": frozenset({"context", "history", "reports", "tree", "read_file", "diff", "submission_content"}),
    "qa": frozenset({"context", "history", "reports", "tree", "read_file", "diff", "submission_content"}),
}


def require(role: str, operation: str):
    if operation not in PERMISSIONS.get(role, ()):
        raise PermissionError(f"{role} cannot use {operation}")
