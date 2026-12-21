
import streamlit as st


def render_html(content):
    """
    Render custom HTML directly through Streamlit.

    Use this function for custom HTML elements.
    Keep ordinary Markdown and charts in their
    normal Streamlit rendering functions.
    """

    st.html(content)
