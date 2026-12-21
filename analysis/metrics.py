
import math


def safe_number(value):
    """
    Convert a value to a finite float.

    Returns None when the value is missing,
    invalid, or not finite.
    """

    try:
        if value is None:
            return None

        number = float(value)

        if not math.isfinite(number):
            return None

        return number

    except (TypeError, ValueError):
        return None


def average_metric(posts, field):
    """
    Calculate the average of a numeric field
    across posts with usable values.

    Posts with missing or invalid values are excluded.
    """

    values = [
        safe_number(post.get(field))
        for post in posts
    ]

    values = [
        value for value in values
        if value is not None
    ]

    if not values:
        return None

    return sum(values) / len(values)


def engagement_total(posts):
    """
    Calculate total likes and comments across posts.

    Missing likes or comments are treated as zero.
    """

    total = 0

    for post in posts:
        likes = safe_number(post.get("like_count"))
        comments = safe_number(post.get("comments_count"))

        if likes is not None:
            total += likes

        if comments is not None:
            total += comments

    return total
