
def get_readiness_color(readiness):
    """
    Return the display color associated with a
    statistical readiness classification.
    """

    colors = {
        "higher_confidence": "#54866B",
        "exploratory": "#B47A40",
        "insufficient_data": "#B76F83"
    }

    return colors.get(readiness, "#897985")


def get_readiness_label(readiness):
    """
    Convert an internal readiness classification
    into a human-readable dashboard label.
    """

    labels = {
        "higher_confidence": "Higher Confidence",
        "exploratory": "Exploratory Analysis",
        "insufficient_data": "Insufficient Data"
    }

    return labels.get(readiness, "Unknown")
