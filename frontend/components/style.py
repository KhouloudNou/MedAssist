
import streamlit as st


def apply_style():

    st.markdown("""
    <link rel="stylesheet"
    href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.7.2/css/all.min.css">

    <style>

    /* BACKGROUND */
    .stApp {
        background-color: #F3F7FB;
        color: #243B4A;
    }

    [data-testid="stToolbar"] {
    display: none;
    }

    /* SIDEBAR */
    [data-testid="stSidebar"] {
        background-color: #153B63;
        border-right: 1px solid #102F50;
    }

    [data-testid="stSidebar"] > div:first-child {
        padding: 25px 18px;
    }

    /* LOGO */
    .logo-box {
        background-color: white;
        padding: 22px 15px;
        border-radius: 16px;
        text-align: center;
        margin-bottom: 30px;
        box-shadow: 0 3px 12px rgba(0,0,0,0.08);
    }

    .logo-box h2 {
        color: #153B63;
        font-size: 23px;
        margin: 8px 0 3px 0;
    }

    .logo-box p {
        color: #71859A;
        font-size: 12px;
        margin: 0;
    }

    /* MENU */
    .nav-title {
        color: #B8D0E5;
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        margin: 15px 0 10px 5px;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] > label {
        display: none;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {
        gap: 8px;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        background-color: transparent;
        border-radius: 10px;
        padding: 10px 12px;
        color: #E2EDF7;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background-color: #28547D;
        color: white;
    }

    /* FOOTER */
    .sidebar-footer {
        border-top: 1px solid #416587;
        margin-top: 35px;
        padding-top: 15px;
        text-align: center;
        color: #B8D0E5;
        font-size: 11px;
    }

    /* TITRES */
    .main-title {
        font-size: 30px;
        font-weight: 700;
        color: #153B63;
    }

    .subtitle {
        color: #71859A;
        font-size: 14px;
    }

    /* CARDS */
    .card {
        background-color: white;
        padding: 22px;
        border-radius: 15px;
        border: 1px solid #DCE7F0;
        box-shadow: 0 3px 12px rgba(21,59,99,0.06);
        min-height: 120px;
    }

    .card i {
        font-size: 25px;
        color: #2878A8;
        margin-bottom: 12px;
    }

    .card h3 {
        font-size: 16px;
        color: #153B63;
    }

    .card p {
        font-size: 13px;
        color: #71859A;
    }

    /* BOUTONS */
    .stButton > button,
    .stFormSubmitButton > button {
        background-color: #2878A8;
        color: white;
        border: none;
        border-radius: 10px;
        padding: 10px 20px;
        font-weight: 600;
    }

    .stButton > button:hover,
    .stFormSubmitButton > button:hover {
        background-color: #1F628C;
        color: white;
        border: none;
    }

    /* FORMULAIRES */
    [data-testid="stForm"] {
        background-color: white;
        padding: 25px;
        border: 1px solid #DCE7F0;
        border-radius: 15px;
    }

    .stTextInput input {
        border-radius: 8px;
        border: 1px solid #DCE7F0;
    }

    .stTextInput input:focus {
        border-color: #2878A8;
    }

    /* TABLEAU */
    [data-testid="stDataFrame"] {
        background-color: white;
        border-radius: 12px;
    }

    </style>
    """, unsafe_allow_html=True)
