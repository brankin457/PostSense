
from postsense.dashboard.components.html import render_html


def show_loading_screen():
    """
    Display the PostSense loading animation.
    """

    render_html("""
    <div class="ps-loader">

        <div class="ps-camera-wrap">

            <div class="ps-camera">📸</div>

            <span class="ps-sparkle one">✦</span>
            <span class="ps-sparkle two">✧</span>
            <span class="ps-sparkle three">✦</span>

        </div>

        <div class="ps-loader-title">
            A little data magic is happening...
        </div>

        <div class="ps-loader-subtitle">
            Gathering your creative insights
        </div>

        <div class="ps-loader-dots">
            <span></span>
            <span></span>
            <span></span>
        </div>

    </div>
    """)
