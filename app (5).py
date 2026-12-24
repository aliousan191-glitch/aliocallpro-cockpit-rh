import streamlit as st
import pandas as pd
from datetime import datetime, date, time, timedelta
from urllib.parse import quote
import io

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    from supabase import create_client, Client
except ImportError:
    create_client = None

st.set_page_config(
    page_title="Aliocallpro — Cockpit Central Multi-Pôles",
    page_icon="📞",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CONNEXION SUPABASE (BASE PARTAGÉE TEMPS RÉEL) ---
@st.cache_resource
def init_supabase():
    try:
        url = st.secrets.get("SUPABASE_URL", "")
        key = st.secrets.get("SUPABASE_KEY", "")
        if url and key and create_client is not None:
            return create_client(url, key)
    except Exception:
        pass
    return None

supabase = init_supabase()
DB_ONLINE = supabase is not None

# --- INITIALISATION SESSION ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_role" not in st.session_state:
    st.session_state.user_role = None
if "user_name" not in st.session_state:
    st.session_state.user_name = ""
if "active_line" not in st.session_state:
    st.session_state.active_line = "+351 308 812 857"

# --- ÉCRAN DE CONNEXION PIN ---
if not st.session_state.authenticated:
    st.markdown("""
        <div style="text-align:center; padding: 2rem 0 1rem 0;">
            <h1 style="color:#2563EB; margin-bottom:0;">📞 aliocallpro — Cockpit Central</h1>
            <p style="color:#64748B;">Recrutement Portugal (Konnecta / TP) • Immobilier & Hôtels Gambie & Sénégal (8%) • VoIP Zadarma</p>
        </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        with st.container(border=True):
            st.subheader("🔐 Accès Sécurisé Équipe")
            if DB_ONLINE:
                st.success("🟢 Base de données Cloud Supabase connectée (Synchronisation temps réel active)")
            else:
                st.warning("🟡 Mode Local (Ajoutez SUPABASE_URL et SUPABASE_KEY dans Streamlit Secrets pour synchroniser toute l'équipe)")

            operator_name = st.text_input("Votre prénom / poste (ex. Aliou, Recruteur 1)", value="Aliou")
            pin_code = st.text_input("Code PIN d'accès", type="password", placeholder="Entrez votre PIN")

            if st.button("Déverrouiller le Cockpit", type="primary", use_container_width=True):
                if pin_code == "1502":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "admin"
                    st.session_state.user_name = operator_name.strip() or "Admin Aliou"
                    st.rerun()
                elif pin_code == "2026":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "recruteur"
                    st.session_state.user_name = operator_name.strip() or "Collaborateur"
                    st.rerun()
                else:
                    st.error("Code PIN incorrect. Veuillez vérifier auprès de l'administrateur.")
    st.stop()

IS_ADMIN = st.session_state.user_role == "admin"

# --- FONCTIONS ACCÈS DONNÉES (SUPABASE OU SESSION LOCALE) ---
if "local_candidats" not in st.session_state:
    st.session_state.local_candidats = []
if "local_investisseurs" not in st.session_state:
    st.session_state.local_investisseurs = []
if "local_rdv" not in st.session_state:
    st.session_state.local_rdv = []
if "local_agents" not in st.session_state:
    st.session_state.local_agents = [
        {"id": 1, "nom": "Sofia", "role": "Assistante RH & Présélection", "pole": "Recrutement PT (Konnecta / TP)", "langues": "Portugais / Français", "autonomie": "Équilibré", "consignes": "Qualifier les candidats pour Konnecta et Teleperformance au Portugal."},
        {"id": 2, "nom": "Binta", "role": "Conseillère Investissement & Hôtels", "pole": "Immobilier Gambie & Sénégal (8%)", "langues": "Anglais / Français", "autonomie": "Équilibré", "consignes": "Qualifier les acheteurs pour hôtels, immeubles et terrains en Gambie et au Sénégal."}
    ]

def get_table(table_name):
    if DB_ONLINE:
        try:
            res = supabase.table(table_name).select("*").order("id", desc=True).execute()
            return res.data or []
        except Exception as e:
            st.error(f"Erreur lecture Supabase ({table_name}) : {e}")
            return []
    else:
        mapping = {
            "candidats": st.session_state.local_candidats,
            "investisseurs": st.session_state.local_investisseurs,
            "rendez_vous": st.session_state.local_rdv,
            "agents_ia": st.session_state.local_agents
        }
        return mapping.get(table_name, [])

def insert_row(table_name, data_dict):
    if DB_ONLINE:
        try:
            supabase.table(table_name).insert(data_dict).execute()
            return True
        except Exception as e:
            st.error(f"Erreur enregistrement Supabase ({table_name}) : {e}")
            return False
    else:
        data_dict["id"] = int(datetime.now().timestamp() * 1000)
        if table_name == "candidats":
            st.session_state.local_candidats.insert(0, data_dict)
        elif table_name == "investisseurs":
            st.session_state.local_investisseurs.insert(0, data_dict)
        elif table_name == "rendez_vous":
            st.session_state.local_rdv.insert(0, data_dict)
        elif table_name == "agents_ia":
            st.session_state.local_agents.insert(0, data_dict)
        return True

def update_row(table_name, row_id, updates):
    if DB_ONLINE:
        try:
            supabase.table(table_name).update(updates).eq("id", row_id).execute()
            return True
        except Exception as e:
            st.error(f"Erreur mise à jour Supabase : {e}")
            return False
    else:
        rows = get_table(table_name)
        for r in rows:
            if r.get("id") == row_id:
                r.update(updates)
        return True

def delete_row(table_name, row_id):
    if DB_ONLINE:
        try:
            supabase.table(table_name).delete().eq("id", row_id).execute()
            return True
        except Exception as e:
            st.error(f"Erreur suppression Supabase : {e}")
            return False
    else:
        if table_name == "candidats":
            st.session_state.local_candidats = [r for r in st.session_state.local_candidats if r.get("id") != row_id]
        elif table_name == "investisseurs":
            st.session_state.local_investisseurs = [r for r in st.session_state.local_investisseurs if r.get("id") != row_id]
        elif table_name == "rendez_vous":
            st.session_state.local_rdv = [r for r in st.session_state.local_rdv if r.get("id") != row_id]
        return True

def clean_phone(phone_str):
    if not phone_str:
        return ""
    return "".join(c for c in str(phone_str) if c.isdigit() or c == "+")

# --- BARRE LATÉRALE (NAVIGATION & VOIP MULTI-LIGNES) ---
with st.sidebar:
    st.markdown(f"### 👤 {st.session_state.user_name}")
    st.caption(f"Rôle : **{'Admin Contrôle Total' if IS_ADMIN else 'Recruteur / Collaborateur'}**")
    if DB_ONLINE:
        st.success("🟢 Cloud Sync : Actif")
    else:
        st.info("🟡 Mode Local (Non synchronisé)")

    st.divider()
    menu = st.radio(
        "Navigation Cockpit",
        [
            "📊 Tableau de Bord Global",
            "🇵🇹 Recrutement PT (Konnecta / TP)",
            "🌍 Immo & Hôtels (Gambie / Sénégal 8%)",
            "🤖 Studio Équipe Agents IA",
            "📅 Calendrier Anti-Double Réservation",
            "📞 Terminal VoIP & Canaux Sourcing"
        ]
    )

    st.divider()
    st.markdown("#### 📞 Ligne Sortante Zadarma")
    lines = {
        "🇵🇹 PT Zadarma (+351 308 812 857)": "+351 308 812 857",
        "🇫🇷 FR Mobile/VoIP (+33 7 56 82 17 84)": "+33 7 56 82 17 84",
        "📱 PT Mobile/WA (+351 920 093 373)": "+351 920 093 373"
    }
    selected_label = st.selectbox("Choisir le numéro appelant :", list(lines.keys()))
    st.session_state.active_line = lines[selected_label]
    st.caption(f"Ligne active : **{st.session_state.active_line}**")

    st.divider()
    if st.button("🔒 Verrouiller la session", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

# CHARGEMENT DONNÉES
candidats = get_table("candidats")
investisseurs = get_table("investisseurs")
rdvs = get_table("rendez_vous")
agents = get_table("agents_ia")

# ==============================================================================
# 1. TABLEAU DE BORD GLOBAL
# ==============================================================================
if menu == "📊 Tableau de Bord Global":
    st.title("📊 Tableau de Bord Central — Aliocallpro")
    st.caption("Vue consolidée en temps réel de vos pôles d'activité et de votre équipe.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Candidats Portugal (Konnecta/TP)", len(candidats))
    recrutes = len([c for c in candidats if c.get("statut") == "Recruté"])
    c2.metric("Candidats Recrutés", recrutes)
    total_comm = sum(float(i.get("commission_estimee") or 0) for i in investisseurs)
    c3.metric("Commissions Immo 8% (Gambie/SN)", f"{total_comm:,.0f} €".replace(",", " "))
    c4.metric("Rendez-vous Planifiés", len(rdvs))

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("🇵🇹 Derniers Candidats (Portugal)")
        if candidats:
            df_c = pd.DataFrame(candidats)[["nom", "ville", "langues", "client_cible", "statut", "score", "cree_par"]]
            st.dataframe(df_c.head(8), use_container_width=True, hide_index=True)
        else:
            st.info("Aucun candidat enregistré pour le moment.")

    with col_b:
        st.subheader("🌍 Derniers Investisseurs (Gambie & Sénégal)")
        if investisseurs:
            df_i = pd.DataFrame(investisseurs)[["nom", "destination", "type_bien", "budget", "commission_estimee", "statut"]]
            st.dataframe(df_i.head(8), use_container_width=True, hide_index=True)
        else:
            st.info("Aucun investisseur enregistré pour le moment.")

# ==============================================================================
# 2. PÔLE RECRUTEMENT PORTUGAL (KONNECTA / TELEPERFORMANCE)
# ==============================================================================
elif menu == "🇵🇹 Recrutement PT (Konnecta / TP)":
    st.title("🇵🇹 Recrutement & Sous-Traitance Portugal")
    st.caption("Pipeline candidats pour Konnecta, Teleperformance et partenaires BPO — avec lecture automatique de CV PDF.")

    tab1, tab2, tab3 = st.tabs(["📋 Pipeline Candidats", "➕ Ajouter / Analyser un CV PDF", "📥 Import / Export CSV"])

    with tab2:
        with st.container(border=True):
            st.subheader("Analyseur de CV PDF & Qualification IA (Sofia RH)")
            uploaded_pdf = st.file_uploader("Téléverser le CV du candidat (PDF)", type=["pdf"])
            mots_cles = st.text_input("Critères de l'offre Konnecta / TP (mots-clés séparés par virgules)",
                                      value="français, portugais, service client, télétravail, castelo branco, covilhã, porto, lisbonne, vente")
            cv_text_extracted = ""
            auto_score = 75

            if uploaded_pdf is not None:
                if PdfReader is not None:
                    try:
                        reader = PdfReader(uploaded_pdf)
                        pages_txt = [p.extract_text() or "" for p in reader.pages]
                        cv_text_extracted = "\n".join(pages_txt)
                        st.text_area("Texte extrait du CV :", cv_text_extracted[:1500], height=140)
                        kw_list = [k.strip().lower() for k in mots_cles.split(",") if k.strip()]
                        hits = [k for k in kw_list if k in cv_text_extracted.lower()]
                        auto_score = min(100, int(45 + (len(hits) / max(1, len(kw_list))) * 55))
                        st.success(f"✅ Score d'adéquation IA calculé : **{auto_score}%** (Mots-clés détectés : {', '.join(hits) if hits else 'Profil généraliste'})")
                    except Exception as e:
                        st.warning(f"Lecture PDF partielle : {e}")
                else:
                    st.warning("Module pypdf non installé.")

            with st.form("form_add_candidat", clear_on_submit=True):
                col1, col2, col3 = st.columns(3)
                nom = col1.text_input("Nom complet du candidat *")
                tel = col2.text_input("Téléphone (ex. +351 910 000 000)")
                email = col3.text_input("Adresse E-mail")

                col4, col5, col6 = st.columns(3)
                ville = col4.text_input("Ville / Zone (Castelo Branco, Porto, Remote...)", value="Castelo Branco")
                langues = col5.text_input("Langues parlées", value="Français C1 / Portugais B2")
                client_cible = col6.selectbox("Client Final", ["Konnecta", "Teleperformance", "Webhelp / Concentrix", "Autre Partenaire PT"])

                col7, col8 = st.columns(2)
                poste = col7.text_input("Intitulé du poste", value="Conseiller Client Francophone")
                statut = col8.selectbox("Étape Pipeline", ["Nouveau CV", "Présélection IA", "Entretien", "Envoyé à Konnecta / TP", "Recruté"])
                notes = st.text_area("Synthèse Sofia IA / Notes recruteur", value=cv_text_extracted[:400] if cv_text_extracted else "")

                if st.form_submit_button("💾 Enregistrer le candidat dans la base partagée", type="primary"):
                    if not nom.strip():
                        st.error("Le nom du candidat est obligatoire.")
                    else:
                        ok = insert_row("candidats", {
                            "nom": nom.strip(),
                            "telephone": tel.strip(),
                            "email": email.strip(),
                            "ville": ville.strip(),
                            "langues": langues.strip(),
                            "poste": poste.strip(),
                            "client_cible": client_cible,
                            "statut": statut,
                            "score": auto_score,
                            "notes": notes.strip(),
                            "cree_par": st.session_state.user_name
                        })
                        if ok:
                            st.success(f"Candidat **{nom}** enregistré et visible par toute l'équipe !")
                            st.rerun()

    with tab1:
        filtre_statut = st.selectbox("Filtrer par étape :", ["Tous", "Nouveau CV", "Présélection IA", "Entretien", "Envoyé à Konnecta / TP", "Recruté"])
        filtered_c = candidats if filtre_statut == "Tous" else [c for c in candidats if c.get("statut") == filtre_statut]

        if not filtered_c:
            st.info("Aucun candidat dans cette étape.")
        else:
            for c in filtered_c:
                with st.container(border=True):
                    top1, top2, top3 = st.columns([3, 2, 2])
                    top1.markdown(f"### {c.get('nom')} — `{c.get('client_cible')}`")
                    top1.caption(f"📍 {c.get('ville')} • 🗣️ {c.get('langues')} • Ajouté par **{c.get('cree_par', 'Équipe')}**")
                    top2.metric("Score IA", f"{c.get('score', 70)}%")
                    new_st = top3.selectbox(
                        "Étape",
                        ["Nouveau CV", "Présélection IA", "Entretien", "Envoyé à Konnecta / TP", "Recruté"],
                        index=["Nouveau CV", "Présélection IA", "Entretien", "Envoyé à Konnecta / TP", "Recruté"].index(c.get("statut", "Nouveau CV")),
                        key=f"st_c_{c.get('id')}"
                    )
                    if new_st != c.get("statut"):
                        update_row("candidats", c.get("id"), {"statut": new_st})
                        st.rerun()

                    if c.get("notes"):
                        st.write(f"📝 *{c.get('notes')}*")

                    # Boutons d'action directe : Zadarma, WhatsApp, Email, Fiche Konnecta, Supprimer (Admin)
                    b1, b2, b3, b4 = st.columns(4)
                    num_clean = clean_phone(c.get("telephone", ""))
                    if num_clean:
                        b1.link_button(f"📞 Zadarma ({st.session_state.active_line})", f"sip:{num_clean}", use_container_width=True)
                        wa_msg = quote(f"Olá {c.get('nom')}, sou da equipa Aliocallpro. Recebemos a sua candidatura para {c.get('poste')} ({c.get('client_cible')}). Podemos falar 5 minutos?")
                        b2.link_button("💬 WhatsApp Candidat", f"https://wa.me/{num_clean.replace('+', '')}?text={wa_msg}", use_container_width=True)
                    if c.get("email"):
                        mail_sub = quote(f"Candidature {c.get('poste')} — Aliocallpro Portugal")
                        b3.link_button("✉️ E-mail", f"mailto:{c.get('email')}?subject={mail_sub}", use_container_width=True)
                    if IS_ADMIN:
                        if b4.button("🗑️ Supprimer", key=f"del_c_{c.get('id')}", use_container_width=True):
                            delete_row("candidats", c.get("id"))
                            st.rerun()

    with tab3:
        if candidats:
            csv_data = pd.DataFrame(candidats).to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Exporter toute la base candidats (CSV)", csv_data, "candidats_aliocallpro_pt.csv", "text/csv")
        if IS_ADMIN:
            up_csv = st.file_uploader("Importer un fichier CSV de candidats", type=["csv"])
            if up_csv is not None and st.button("Importer les lignes dans la base"):
                df_up = pd.read_csv(up_csv)
                for _, row in df_up.iterrows():
                    insert_row("candidats", {
                        "nom": str(row.get("nom", row.get("Nom", "Candidat"))),
                        "telephone": str(row.get("telephone", row.get("Telephone", ""))),
                        "email": str(row.get("email", row.get("Email", ""))),
                        "ville": str(row.get("ville", row.get("Ville", "Portugal"))),
                        "langues": str(row.get("langues", "Français / Portugais")),
                        "poste": str(row.get("poste", "Conseiller Client")),
                        "client_cible": str(row.get("client_cible", "Konnecta")),
                        "statut": "Nouveau CV",
                        "score": 75,
                        "notes": str(row.get("notes", "")),
                        "cree_par": st.session_state.user_name
                    })
                st.success("Import terminé !")
                st.rerun()

# ==============================================================================
# 3. PÔLE IMMOBILIER & HÔTELS (GAMBIE & SÉNÉGAL — 8 %)
# ==============================================================================
elif menu == "🌍 Immo & Hôtels (Gambie / Sénégal 8%)":
    st.title("🌍 Immobilier, Hôtels & Terrains — Gambie & Sénégal (8%)")
    st.caption("Suivi des investisseurs internationaux, calcul automatique de votre commission 8% et générateur de Teasers Binta IA (EN/FR).")

    tab_i1, tab_i2, tab_i3 = st.tabs(["💼 Pipeline Investisseurs (8%)", "➕ Ajouter un Investisseur", "📄 Générateur Teaser Confidentiel (EN/FR)"])

    with tab_i2:
        with st.form("form_add_inv", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            nom_i = c1.text_input("Nom de l'investisseur / Groupe *")
            pays_orig = c2.text_input("Pays d'origine (UK, France, Diaspora, Suisse...)", value="France / Diaspora")
            tel_i = c3.text_input("Téléphone / WhatsApp")

            c4, c5, c6 = st.columns(3)
            email_i = c4.text_input("E-mail")
            dest = c5.selectbox("Destination Cible", ["Gambie (Kololi / Kotu / Bijilo / Banjul)", "Sénégal (Dakar / Saly / Somone / Cap Skirring)"])
            type_b = c6.selectbox("Type d'Actif", ["Hôtel / Complexe Touristique", "Immeuble de Rapport", "Terrain / Foncier", "Villa / Résidence Haut Standing"])

            c7, c8 = st.columns(2)
            budget = c7.number_input("Budget d'investissement estimé (€)", min_value=0, value=500000, step=25000)
            statut_i = c8.selectbox("Étape", ["Nouveau Lead", "Qualification Budget", "Teaser Envoyé", "Visio / Visite sur Place", "Offre / Compromis", "Vendu (8%)"])
            notes_i = st.text_area("Critères de recherche / Notes Binta IA")

            comm_calc = round(budget * 0.08, 2)
            st.info(f"💰 Commission Aliocallpro calculée (8%) : **{comm_calc:,.2f} €**".replace(",", " "))

            if st.form_submit_button("💾 Enregistrer l'investisseur", type="primary"):
                if not nom_i.strip():
                    st.error("Le nom est obligatoire.")
                else:
                    insert_row("investisseurs", {
                        "nom": nom_i.strip(),
                        "pays_origine": pays_orig.strip(),
                        "telephone": tel_i.strip(),
                        "email": email_i.strip(),
                        "destination": dest,
                        "type_bien": type_b,
                        "budget": budget,
                        "commission_estimee": comm_calc,
                        "statut": statut_i,
                        "notes": notes_i.strip(),
                        "cree_par": st.session_state.user_name
                    })
                    st.success(f"Investisseur **{nom_i}** enregistré !")
                    st.rerun()

    with tab_i1:
        if not investisseurs:
            st.info("Aucun investisseur enregistré.")
        else:
            for inv in investisseurs:
                with st.container(border=True):
                    k1, k2, k3 = st.columns([3, 2, 2])
                    k1.markdown(f"### {inv.get('nom')} — `{inv.get('destination')}`")
                    k1.caption(f"🏢 {inv.get('type_bien')} • Origine : {inv.get('pays_origine')} • Par **{inv.get('cree_par', 'Équipe')}**")
                    k2.metric("Budget / Comm. 8%", f"{float(inv.get('budget', 0)):,.0f} €".replace(",", " "), f"+{float(inv.get('commission_estimee', 0)):,.0f} € (8%)".replace(",", " "))
                    etapes_i = ["Nouveau Lead", "Qualification Budget", "Teaser Envoyé", "Visio / Visite sur Place", "Offre / Compromis", "Vendu (8%)"]
                    cur_i = inv.get("statut", "Nouveau Lead")
                    new_si = k3.selectbox("Étape", etapes_i, index=etapes_i.index(cur_i) if cur_i in etapes_i else 0, key=f"st_i_{inv.get('id')}")
                    if new_si != cur_i:
                        update_row("investisseurs", inv.get("id"), {"statut": new_si})
                        st.rerun()

                    if inv.get("notes"):
                        st.write(f"📝 *{inv.get('notes')}*")

                    b1, b2, b3, b4 = st.columns(4)
                    num_i = clean_phone(inv.get("telephone", ""))
                    if num_i:
                        b1.link_button("📞 Appeler Zadarma", f"sip:{num_i}", use_container_width=True)
                        b2.link_button("💬 WhatsApp Investisseur", f"https://wa.me/{num_i.replace('+', '')}", use_container_width=True)
                    if inv.get("email"):
                        b3.link_button("✉️ E-mail", f"mailto:{inv.get('email')}", use_container_width=True)
                    if IS_ADMIN and b4.button("🗑️ Supprimer", key=f"del_i_{inv.get('id')}", use_container_width=True):
                        delete_row("investisseurs", inv.get("id"))
                        st.rerun()

    with tab_i3:
        st.subheader("Générateur de Teaser Confidentiel (Binta IA — Anglais / Français)")
        col_t1, col_t2 = st.columns(2)
        lang_t = col_t1.selectbox("Langue du Teaser", ["Anglais (International / UK / Gambie)", "Français (Sénégal / Francophones)"])
        pays_t = col_t2.selectbox("Pays du bien", ["The Gambia (Kololi / Kotu / Bijilo)", "Sénégal (Dakar / Saly / Somone)"])
        actif_t = st.text_input("Description courte du bien (sans adresse exacte)", value="Boutique Hotel 35 rooms with pool & beach access")
        prix_t = st.text_input("Prix demandé (FAI)", value="1,200,000 EUR")

        if "Anglais" in lang_t:
            teaser_txt = f"""CONFIDENTIAL INVESTMENT TEASER — {pays_t.upper()}
Asset: {actif_t}
Asking Price: {prix_t}

Dear Investor,
On behalf of Aliocallpro — International Real Estate & Hospitality, we are pleased to present an exclusive off-market acquisition opportunity in {pays_t}.
Full financial data, occupancy rates, and exact location are disclosed upon qualification call and NDA confirmation.

Would you be available for a 15-minute video briefing this week?

Best regards,
Aliou Sané — Aliocallpro / International Real Estate & Hospitality"""
        else:
            teaser_txt = f"""DOSSIER CONFIDENTIEL D'INVESTISSEMENT — {pays_t.upper()}
Actif : {actif_t}
Prix de présentation : {prix_t}

Bonjour,
Au nom d'Aliocallpro — Pôle Immobilier & Hôtellerie Internationale, nous avons le plaisir de vous présenter une opportunité d'acquisition confidentielle à {pays_t}.
Les éléments financiers complets et la localisation exacte sont transmis après un premier échange de qualification.

Seriez-vous disponible pour un point en visioconférence de 15 minutes cette semaine ?

Cordialement,
Aliou Sané — Aliocallpro / International Real Estate & Hospitality"""
        st.text_area("Teaser prêt à copier-coller :", teaser_txt, height=260)

# ==============================================================================
# 4. STUDIO ÉQUIPE AGENTS IA
# ==============================================================================
elif menu == "🤖 Studio Équipe Agents IA":
    st.title("🤖 Studio Équipe Agents IA — Aliocallpro")
    st.caption("Recrutez et configurez vos agents IA spécialisés par activité.")

    c_left, c_right = st.columns([1.3, 1])
    with c_left:
        st.subheader("Vos Agents IA Actifs")
        for ag in agents:
            with st.container(border=True):
                st.markdown(f"#### 🤖 {ag.get('nom')} — {ag.get('role')}")
                st.caption(f"Pôle : **{ag.get('pole')}** • Langues : **{ag.get('langues')}** • Autonomie : **{ag.get('autonomie')}**")
                st.write(ag.get("consignes"))

    with c_right:
        if IS_ADMIN:
            with st.container(border=True):
                st.subheader("➕ Recruter un Nouvel Agent IA")
                with st.form("form_new_agent", clear_on_submit=True):
                    ag_nom = st.text_input("Prénom de l'agent (ex. Kévin, Fatou, Tiago)")
                    ag_role = st.text_input("Fonction (ex. Chasseur de mandats Sénégal)")
                    ag_pole = st.selectbox("Pôle rattaché", ["Recrutement PT (Konnecta / TP)", "Immobilier Gambie & Sénégal (8%)", "Partenariats B2B", "Autre"])
                    ag_lang = st.text_input("Langues", value="Français / Anglais / Portugais")
                    ag_auto = st.selectbox("Niveau d'autonomie", ["Supervisé", "Équilibré", "Autonome"])
                    ag_cons = st.text_area("Consignes et règles métier strictes")
                    if st.form_submit_button("Recruter cet Agent IA", type="primary", use_container_width=True):
                        if ag_nom.strip():
                            insert_row("agents_ia", {
                                "nom": ag_nom.strip(),
                                "role": ag_role.strip(),
                                "pole": ag_pole,
                                "langues": ag_lang.strip(),
                                "autonomie": ag_auto,
                                "consignes": ag_cons.strip()
                            })
                            st.success(f"Agent **{ag_nom}** recruté !")
                            st.rerun()
        else:
            st.info("Seul Admin Aliou (PIN 1502) peut recruter de nouveaux agents IA.")

# ==============================================================================
# 5. CALENDRIER ANTI-DOUBLE RÉSERVATION
# ==============================================================================
elif menu == "📅 Calendrier Anti-Double Réservation":
    st.title("📅 Calendrier Partagé Anti-Double Réservation")
    st.caption("Vérification automatique des conflits horaires sur toute l'équipe avant chaque validation.")

    col_cal1, col_cal2 = st.columns([1, 1.4])
    with col_cal1:
        with st.container(border=True):
            st.subheader("➕ Planifier un Rendez-vous")
            with st.form("form_rdv", clear_on_submit=True):
                titre_r = st.text_input("Objet du RDV * (ex. Entretien Konnecta / Visio Hôtel Gambie)")
                pole_r = st.selectbox("Pôle", ["Recrutement PT", "Immobilier Gambie / Sénégal", "Partenariat B2B"])
                date_r = st.date_input("Date du RDV", value=date.today())
                heure_r = st.time_input("Heure de début", value=time(10, 0))
                duree_r = st.selectbox("Durée (minutes)", [15, 30, 45, 60])
                contact_r = st.text_input("Nom du contact")
                tel_r = st.text_input("Téléphone / WhatsApp")
                notes_r = st.text_area("Notes / Lien Visio")

                if st.form_submit_button("Vérifier et Réserver le Créneau", type="primary", use_container_width=True):
                    if not titre_r.strip():
                        st.error("L'objet du rendez-vous est obligatoire.")
                    else:
                        # CONTRÔLE ANTI-DOUBLE RÉSERVATION
                        new_start = datetime.combine(date_r, heure_r)
                        new_end = new_start + timedelta(minutes=int(duree_r))
                        conflit = None

                        for existing in rdvs:
                            if str(existing.get("date_rdv")) == str(date_r):
                                h_str = str(existing.get("heure_debut", "00:00"))[:5]
                                ex_h, ex_m = map(int, h_str.split(":"))
                                ex_start = datetime.combine(date_r, time(ex_h, ex_m))
                                ex_end = ex_start + timedelta(minutes=int(existing.get("duree_min", 30)))
                                if new_start < ex_end and new_end > ex_start:
                                    conflit = existing
                                    break

                        if conflit:
                            st.error(f"⛔ DOUBLE RÉSERVATION BLOQUÉE ! Un rendez-vous existe déjà sur ce créneau : **{conflit.get('titre')}** à **{str(conflit.get('heure_debut'))[:5]}** ({conflit.get('duree_min')} min) réservé par **{conflit.get('cree_par')}**.")
                        else:
                            insert_row("rendez_vous", {
                                "titre": titre_r.strip(),
                                "pole": pole_r,
                                "date_rdv": str(date_r),
                                "heure_debut": heure_r.strftime("%H:%M:%S"),
                                "duree_min": int(duree_r),
                                "contact": contact_r.strip(),
                                "telephone": tel_r.strip(),
                                "ligne_voip": st.session_state.active_line,
                                "notes": notes_r.strip(),
                                "cree_par": st.session_state.user_name
                            })
                            st.success(f"✅ Créneau confirmé et verrouillé pour toute l'équipe le {date_r} à {heure_r.strftime('%H:%M')} !")
                            st.rerun()

    with col_cal2:
        st.subheader("Agenda de l'Équipe (Créneaux verrouillés)")
        if not rdvs:
            st.info("Aucun rendez-vous planifié pour le moment.")
        else:
            for r in rdvs:
                with st.container(border=True):
                    rc1, rc2 = st.columns([3, 1])
                    rc1.markdown(f"**📆 {r.get('date_rdv')} à {str(r.get('heure_debut'))[:5]}** ({r.get('duree_min')} min) — **{r.get('titre')}**")
                    rc1.caption(f"Contact : {r.get('contact')} ({r.get('telephone')}) • Pôle : {r.get('pole')} • Ligne : {r.get('ligne_voip')} • Par **{r.get('cree_par')}**")
                    if IS_ADMIN and rc2.button("Annuler", key=f"del_r_{r.get('id')}"):
                        delete_row("rendez_vous", r.get("id"))
                        st.rerun()

# ==============================================================================
# 6. TERMINAL VOIP & CANAUX SOURCING
# ==============================================================================
elif menu == "📞 Terminal VoIP & Canaux Sourcing":
    st.title("📞 Terminal d'Appel Zadarma & Canaux Sourcing")

    v1, v2 = st.columns(2)
    with v1:
        with st.container(border=True):
            st.subheader("Terminal d'Appel Rapide")
            st.info(f"Ligne sélectionnée : **{st.session_state.active_line}**")
            indicatif = st.selectbox("Indicatif Pays", ["+351 (Portugal)", "+33 (France)", "+220 (Gambie)", "+221 (Sénégal)", "+44 (UK)"])
            num_raw = st.text_input("Numéro à composer (sans indicatif)", placeholder="920093373")
            msg_wa = st.text_area("Message WhatsApp rapide", value="Bonjour, Aliou Sané d'Aliocallpro à l'appareil...")

            if num_raw.strip():
                prefix = indicatif.split(" ")[0]
                full_num = clean_phone(prefix + num_raw)
                st.code(full_num, language="text")
                b_z1, b_z2, b_wa = st.columns(3)
                b_z1.link_button("📞 Zadarma (sip:)", f"sip:{full_num}", use_container_width=True)
                b_z2.link_button("📲 Softphone (callto:)", f"callto:{full_num}", use_container_width=True)
                b_wa.link_button("💬 WhatsApp Direct", f"https://wa.me/{full_num.replace('+', '')}?text={quote(msg_wa)}", use_container_width=True)

    with v2:
        with st.container(border=True):
            st.subheader("🔍 Canaux de Recherche Clients & Partenaires")
            st.markdown("""
            **🇵🇹 Recrutement Portugal (Konnecta / TP) :**
            * [LinkedIn Candidats Francophones Portugal](https://www.linkedin.com/search/results/people/?keywords=francophone%20service%20client%20portugal)
            * [Net-Empregos Portugal (Offres & CV)](https://www.net-empregos.com/)
            * [Indeed Portugal Francophone](https://pt.indeed.com/jobs?q=french)

            **🇬🇲 🇸🇳 Investisseurs Immobilier & Hôtels (Gambie & Sénégal 8%) :**
            * [LinkedIn Hospitality & Hotel Investors Africa](https://www.linkedin.com/search/results/people/?keywords=hotel%20investor%20west%20africa)
            * [Access Gambia Real Estate](https://www.accessgambia.com/)
            * [Expat-Dakar Immobilier Sénégal](https://www.expat-dakar.com/immobilier)
            """)
