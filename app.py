import streamlit as st

#Page Configuration
st.set_page_config(
    page_title="PostSense",
    page_icon="📲",
    layout="wide",
)

#Main Heading
st.title("PostSense")
st.subheader("Less guessing. Less analyzing. More Creating.")

st.write(
    "PostSense helps you understand what is working in your social media "
    "content so you can make more informed decisions about what to post next."
)

st.divider()

#Dashboard Overview

st.header("Your Content Dashboard")

col1,col2,col3 = st.columns(3)

with col1:
    st.metric("Posts Analyzed","0")

with col2:
    st.metric("Top Performing Posts","0")

with col3:
    st.metric("Photos to Analyze", "0")

st.divider()

#Connecting Instagram

st.header("Connect Your Instagram Account")

st.write(
    "Connect your professional / business Instagram account to begin analyzing "
    "your historical content and performance metrics."
)

if st.button("Connect Instagram"):
    st.info("Instagram authentication will be implemented at a later stage of development. Please check back soon!")

st.divider()

#Uploading Photos
st.header("Analyze New Photos")

uploaded_files = st.file_uploader(
    "Upload photos to analyze their performance potential",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=True,
)

if uploaded_files:
    st.success(f"{len(uploaded_files)} photo(s) uploaded successfully!")
    for photo in uploaded_files:
        st.image(photo, caption=photo.name, width=300)

