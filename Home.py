import streamlit as st

st.set_page_config(
    page_title="Mada Whale Shark Project",
    page_icon="🦈",
    layout="wide",
)

from app.landingpage import main

main()
