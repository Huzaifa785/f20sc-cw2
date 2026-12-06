# input checks shared by the cli and the gui, they raise ValueError with a readable message

TIME_CONTROLS = ["bullet", "blitz", "rapid"]


def check_time_control(time_control):
    if time_control not in TIME_CONTROLS:
        raise ValueError(f"Invalid time control '{time_control}'. Choose one of: {', '.join(TIME_CONTROLS)}")


def check_rating_range(min_rating, max_rating):
    # None means no limit on that side
    for rating in (min_rating, max_rating):
        if rating is not None and rating < 0:
            raise ValueError("Ratings cannot be negative")
    if min_rating is not None and max_rating is not None and min_rating > max_rating:
        raise ValueError(f"Minimum rating ({min_rating}) is higher than maximum rating ({max_rating})")
