
from postsense.dashboard.components.html import render_html


def apply_global_styles():
    """
    Apply the global PostSense CSS design system.
    """

    render_html("""
   <style>

    /* TABLE CONTAINERS */

    div[data-testid="stDataFrame"],
    div[data-testid="stTable"] {
        background-color: #FFFFFF !important;
        border: 1px solid #F2E0E7 !important;
        border-radius: 14px !important;
        overflow: hidden;
        box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
    }

    :root {
        --ps-background: #FFFBFC;
        --ps-white: #FFFFFF;
        --ps-pink: #FCEEF3;
        --ps-light-pink: #FFF5F8;
        --ps-rose: #D887A5;
        --ps-coral: #E89AAE;
        --ps-dark: #51434B;
        --ps-text: #70616A;
        --ps-muted: #9A8992;
        --ps-border: #F2E0E7;
        --ps-grid: #F8E8EE;
    }

    .stApp {
        background-color: var(--ps-background);
        color: var(--ps-dark);
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 4rem;
        max-width: 1450px;
    }

    /* SIDEBAR */

    section[data-testid="stSidebar"] {
        background-color: #FFF2F6;
        border-right: 1px solid #F2E0E7;
    }

    /* HEADINGS */

    h1, h2, h3 {
        color: #594452 !important;
        font-family: 'Trebuchet MS', sans-serif;
    }

    h1 {
        font-size: 2.8rem !important;
        font-weight: 800 !important;
    }

    h2 {
        font-size: 1.65rem !important;
        font-weight: 700 !important;
    }

    h3 {
        font-size: 1.15rem !important;
    }

    p, label, .stMarkdown {
        color: var(--ps-text);
    }

    /* METRIC CARDS */

    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #F2E0E7;
        border-radius: 18px;
        padding: 18px 20px;
        box-shadow: 0 4px 14px rgba(180, 115, 142, 0.055);
    }

    div[data-testid="stMetricLabel"] {
        color: #917C88 !important;
        font-size: 0.88rem;
    }

    div[data-testid="stMetricValue"] {
        color: #C27494 !important;
        font-weight: 750;
    }

    /* BUTTONS */

    .stButton > button,
    .stLinkButton > a {
        background-color: #D887A5;
        color: white !important;
        border: none;
        border-radius: 12px;
        font-weight: 650;
        padding: 0.55rem 1.2rem;
        transition: all 0.2s ease;
    }

    .stButton > button:hover,
    .stLinkButton > a:hover {
        background-color: #BE6F90;
        color: white !important;
        border: none;
        transform: translateY(-1px);
    }

    /* TABS AND EXPANDERS */

    button[data-baseweb="tab"] {
        color: #806B78;
        font-weight: 650;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #C27494;
        border-bottom-color: #D887A5;
    }

    div[data-testid="stExpander"] {
        background-color: #FFFFFF;
        border: 1px solid #F2E0E7;
        border-radius: 14px;
    }

    /* CUSTOM CARDS */

    .ps-card {
        background: #FFFFFF;
        border: 1px solid #F2E0E7;
        border-radius: 18px;
        padding: 22px;
        margin-bottom: 12px;
        box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
    }

    .ps-pink {
        background: #FFF1F5;
        border: 1px solid #F5DCE6;
        border-radius: 16px;
        padding: 20px;
    }

    .ps-lavender {
        background: #F7F3FC;
        border: 1px solid #EAE2F4;
        border-radius: 16px;
        padding: 20px;
    }

    .ps-sage {
        background: #F2F8F3;
        border: 1px solid #DDEADF;
        border-radius: 16px;
        padding: 20px;
    }

    .ps-cream {
        background: #FFFAF3;
        border: 1px solid #F1E5D4;
        border-radius: 16px;
        padding: 20px;
    }

    .ps-label {
        color: #927E8B;
        font-size: 0.82rem;
        font-weight: 600;
        margin-bottom: 5px;
    }

    .ps-number {
        color: #C27494;
        font-size: 2rem;
        font-weight: 800;
    }

    .ps-small {
        color: #8B7B85;
        font-size: 0.82rem;
        line-height: 1.5;
    }

    .ps-divider {
        border-top: 1px solid #F2E0E7;
        margin: 22px 0;
    }

    /* HERO */

    .ps-hero {
        background: linear-gradient(
            120deg,
            #FFF0F5 0%,
            #FFFFFF 65%,
            #FFF5F7 100%
        );
        border: 1px solid #F2E0E7;
        border-radius: 22px;
        padding: 30px;
        margin-bottom: 25px;
        box-shadow: 0 4px 16px rgba(180, 115, 142, 0.035);
    }

    .ps-hero h1 {
        color: #75475E !important;
        margin-bottom: 5px;
    }

    .ps-hero p {
        color: #775E70;
        font-size: 1rem;
    }

    /* CHART CARDS */

    div[data-testid="stVegaLiteChart"] {
        background: #FFFFFF !important;
        border: 1px solid #F2E0E7 !important;
        border-radius: 18px !important;
        padding: 16px 12px !important;
        box-shadow: 0 4px 14px rgba(180, 115, 142, 0.045);
        overflow: hidden;
    }

    div[data-testid="stVegaLiteChart"] canvas,
    div[data-testid="stVegaLiteChart"] svg {
        background: #FFFFFF;
    }

    /* LOADING ANIMATION */

    .ps-loader {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        min-height: 330px;
        background: linear-gradient(
            135deg,
            #FFF5F8,
            #FFFFFF,
            #FFF1F5
        );
        border: 1px solid #F3E0E7;
        border-radius: 24px;
        margin: 20px 0;
        position: relative;
        overflow: hidden;
    }

    .ps-camera-wrap {
        position: relative;
        width: 120px;
        height: 120px;
        display: flex;
        justify-content: center;
        align-items: center;
        animation: camera-float 2.2s ease-in-out infinite;
    }

    .ps-camera {
        font-size: 4.2rem;
        filter: drop-shadow(
            0 6px 8px rgba(190, 111, 144, 0.16)
        );
    }

    .ps-sparkle {
        position: absolute;
        font-size: 1.25rem;
        animation: sparkle 2s ease-in-out infinite;
    }

    .ps-sparkle.one {
        top: 4px;
        right: 5px;
        animation-delay: 0s;
    }

    .ps-sparkle.two {
        bottom: 14px;
        left: 0;
        animation-delay: 0.6s;
    }

    .ps-sparkle.three {
        top: 28px;
        left: 4px;
        font-size: 0.9rem;
        animation-delay: 1s;
    }

    .ps-loader-title {
        color: #B96F8D;
        font-size: 1.35rem;
        font-weight: 750;
        margin-top: 12px;
        text-align: center;
    }

    .ps-loader-subtitle {
        color: #9A8490;
        font-size: 0.9rem;
        margin-top: 7px;
        text-align: center;
    }

    .ps-loader-dots {
        display: flex;
        gap: 7px;
        margin-top: 18px;
    }

    .ps-loader-dots span {
        width: 8px;
        height: 8px;
        background: #D887A5;
        border-radius: 50%;
        animation: dot-bounce 1.2s ease-in-out infinite;
    }

    .ps-loader-dots span:nth-child(2) {
        animation-delay: 0.15s;
    }

    .ps-loader-dots span:nth-child(3) {
        animation-delay: 0.3s;
    }

    @keyframes camera-float {
        0%, 100% {
            transform: translateY(0) rotate(-3deg);
        }
        50% {
            transform: translateY(-13px) rotate(3deg);
        }
    }

    @keyframes sparkle {
        0%, 100% {
            opacity: 0.3;
            transform: scale(0.7) rotate(0deg);
        }
        50% {
            opacity: 1;
            transform: scale(1.25) rotate(25deg);
        }
    }

    @keyframes dot-bounce {
        0%, 80%, 100% {
            transform: translateY(0);
            opacity: 0.5;
        }
        40% {
            transform: translateY(-7px);
            opacity: 1;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .ps-camera-wrap,
        .ps-sparkle,
        .ps-loader-dots span {
            animation: none !important;
        }
    }

    /* FOOTER */

    .ps-footer {
        text-align: center;
        color: #A28F9A;
        font-size: 0.8rem;
        padding: 30px 0 10px;
    }

    </style>
    """)
