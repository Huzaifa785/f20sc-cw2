"""
Input checks shared by the command line and the GUI.

Each function raises ValueError with a message that can be shown to the user.
"""

# Time controls that exist in the processed CSV
TIME_CONTROLS = ["bullet", "blitz", "rapid"]


def check_time_control(time_control):
    """Make sure time_control is 'bullet', 'blitz' or 'rapid'."""
    if time_control not in TIME_CONTROLS:
        raise ValueError(f"Invalid time control '{time_control}'. Choose one of: {', '.join(TIME_CONTROLS)}")


def check_rating_range(min_rating, max_rating):
    """Make sure the rating range makes sense. Either end can be None (no limit)."""
    for rating in (min_rating, max_rating):
        if rating is not None and rating < 0:
            raise ValueError("Ratings cannot be negative")
    if min_rating is not None and max_rating is not None and min_rating > max_rating:
        raise ValueError(f"Minimum rating ({min_rating}) is higher than maximum rating ({max_rating})")
