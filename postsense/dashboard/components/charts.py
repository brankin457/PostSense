
def style_chart(chart, height=300):
    """
    Apply consistent PostSense styling while allowing
    the chart to resize to its available container width.
    """

    return (
        chart
        .properties(
            width="container",
            height=height,
            background="#FFFFFF"
        )
        .configure_view(
            stroke="#F2E0E7",
            strokeWidth=1
        )
        .configure_axis(
            gridColor="#F8E8EE",
            gridWidth=1,
            domainColor="#EEDCE4",
            tickColor="#EEDCE4",
            labelColor="#786873",
            titleColor="#786873",
            labelFont="Arial",
            titleFont="Arial",
            labelFontSize=12,
            titleFontSize=12
        )
        .configure_legend(
            labelColor="#786873",
            titleColor="#786873"
        )
    )
