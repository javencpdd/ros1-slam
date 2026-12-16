"""Pure status-to-quality mapping for the mcl_3dl status bridge."""
NORMAL = 0
GLOBAL_LOCALIZATION = 1
EXPANSION_RESETTING = 2
ERROR_POINTS_NOT_FOUND = 1
CONVERGED = 1
LARGE_STD = 2


def quality_from_status(message):
    if message is None:
        return 'unknown'
    if getattr(message, 'error', 0) == ERROR_POINTS_NOT_FOUND:
        return 'lost'
    if getattr(message, 'status', 0) != NORMAL:
        return 'relocalizing'
    convergence = getattr(message, 'convergence_status', 0)
    if convergence == CONVERGED:
        return 'converged'
    if convergence == LARGE_STD:
        return 'relocalizing'
    return 'relocalizing'
