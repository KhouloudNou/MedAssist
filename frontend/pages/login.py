
import streamlit as st
import datetime

from frontend.services.patient_service import login_user


def afficher_login(cookie_manager):

    st.markdown(
        '<h1 style="text-align:center;">MediAssist</h1>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p style="text-align:center;">'
        'Gestion intelligente des dossiers médicaux'
        '</p>',
        unsafe_allow_html=True
    )

    st.write("")

    espace = st.columns([1, 2, 1])

    with espace[1]:

        with st.container(border=True):

            st.subheader("Connexion")

            with st.form("form_login"):

                username = st.text_input("Identifiant")

                password = st.text_input(
                    "Mot de passe",
                    type="password"
                )

                connexion = st.form_submit_button(
                    "Se connecter",
                    use_container_width=True
                )

            if connexion:

                if not username or not password:
                    st.warning("Veuillez remplir tous les champs.")

                else:
                    resultat = login_user(username, password)

                    if resultat is None:
                        st.error(
                            "Identifiant ou mot de passe incorrect, "
                            "ou serveur indisponible."
                        )

                    else:
                        token = resultat.get("session_token")

                        if not token:
                            st.error("Token de session manquant.")
                            return

                        cookie_manager.set(
                            "mediassist_session",
                            token,
                            key="set_mediassist_session",
                            expires_at=(
                                datetime.datetime.now()
                                + datetime.timedelta(days=7)
                            ),
                            same_site="lax"
                        )

                        st.session_state["user"] = {
                            "username": resultat["username"],
                            "role": resultat["role"]
                        }

                        st.session_state["session_token"] = token
                        st.session_state["page"] = "Tableau de bord"
                        st.session_state["menu_medecin"] = "Tableau de bord"
                        st.session_state["login_cookie_pending"] = True

                        st.success("Connexion réussie !")

            if st.session_state.get("login_cookie_pending"):

                if st.button(
                    "Continuer",
                    use_container_width=True,
                    key="continuer_apres_login"
                ):
                    st.session_state.pop(
                        "login_cookie_pending",
                        None
                    )
                    st.rerun()
