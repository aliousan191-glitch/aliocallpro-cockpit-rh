import streamlit as st
import pandas as pd
import sqlite3
import json
import re
from datetime import datetime, date, time, timedelta
from urllib.parse import quote
import io

try:
    from pypdf import PdfReader
    HAS_PYPDF = True
except ImportError:
    HAS_PYPDF = False

st.set_page_config(
    page_title="aliocallpro — Cockpit Central Multi-Pôles & VoIP",
    page_icon="📞",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- STYLE PERSONNALISÉ SOMBRE (STYLE ALIOCALLPRO) ---
st.markdown("""
<style>
    .stApp {
        background-color: #0b0f19;
        color: #f1f5f9;
    }
    section[data-testid="stSidebar"] {
        background-color: #111827;
        border-right: 1px solid #1f2937;
    }
    .alio-card {
        background-color: #161f33;
        border: 1px solid #1f2937;
        border-radius: 14px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .alio-badge-green {
        background-color: rgba(16, 185, 129, 0.15);
        color: #34d399;
        border: 1px solid rgba(16, 185, 129, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
    .alio-badge-blue {
        background-color: rgba(37, 99, 235, 0.2);
        color: #60a5fa;
        border: 1px solid rgba(59, 130, 246, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
    .alio-badge-amber {
        background-color: rgba(245, 158, 11, 0.15);
        color: #fbbf24;
        border: 1px solid rgba(245, 158, 11, 0.4);
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
    .voip-btn {
        display: inline-block;
        padding: 6px 12px;
        border-radius: 8px;
        text-decoration: none;
        font-weight: 600;
        font-size: 12px;
        margin-right: 6px;
        margin-top: 6px;
    }
    .btn-zadarma { background-color: #1d4ed8; color: #ffffff !important; }
    .btn-wa { background-color: #059669; color: #ffffff !important; }
    .btn-mail { background-color: #334155; color: #f8fafc !important; }
</style>
""", unsafe_allow_html=True)

# --- BASE DE DONNÉES SQLITE LOCALE / PERSISTANTE ---
DB_PATH = "aliocallpro_cockpit.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Table Candidats (Recrutement PT : Konnecta, Teleperformance, etc.)
    c.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            telephone TEXT,
            email TEXT,
            ville TEXT,
            langues TEXT,
            client_cible TEXT,
            poste TEXT,
            statut TEXT,
            score_ia INTEGER DEFAULT 0,
            notes TEXT,
            cv_resume TEXT,
            created_at TEXT
        )
    """)

    # Table Investisseurs & Biens (Gambie & Sénégal — Commission 8 %)
    c.execute("""
        CREATE TABLE IF NOT EXISTS real_estate_leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            telephone TEXT,
            email TEXT,
            pays_cible TEXT,
            ville_zone TEXT,
            type_bien TEXT,
            budget_eur REAL DEFAULT 0,
            commission_estimee REAL DEFAULT 0,
            langue TEXT,
            statut TEXT,
            notes TEXT,
            created_at TEXT
        )
    """)

    # Table Agents IA Recrutés
    c.execute("""
        CREATE TABLE IF NOT EXISTS ai_agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            role TEXT,
            pole TEXT,
            langues TEXT,
            autonomie TEXT,
            empathie INTEGER,
            persuasion INTEGER,
            precision INTEGER,
            instructions TEXT,
            actif INTEGER DEFAULT 1
        )
    """)

    # Table Calendrier Anti-Double Réservation
    c.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titre TEXT NOT NULL,
            pole TEXT,
            contact_nom TEXT,
            contact_tel TEXT,
            collaborateur TEXT,
            date_rdv TEXT NOT NULL,
            heure_debut TEXT NOT NULL,
            duree_min INTEGER DEFAULT 30,
            canal TEXT,
            notes TEXT
        )
    """)

    # Table Journal d'appels VoIP
    c.execute("""
        CREATE TABLE IF NOT EXISTS call_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_heure TEXT,
            ligne_sortante TEXT,
            destinataire TEXT,
            numero TEXT,
            pole TEXT,
            resultat TEXT
        )
    """)

    # Données initiales si tables vides
    c.execute("SELECT COUNT(*) FROM ai_agents")
    if c.fetchone()[0] == 0:
        default_agents = [
            ("Sofia", "Chargée de Recrutement & Qualification CV", "Recrutement Portugal (Konnecta / TP)", "Portugais, Français", "Équilibré", 80, 75, 90,
             "Tu es Sofia, recruteuse chez Aliocallpro Portugal. Tu analyses les CV pour Konnecta et Teleperformance (Castelo Branco, Covilhã, Porto, Lisbonne, télétravail). Tu vérifies le niveau de français (B2/C1), la disponibilité immédiate et la localisation au Portugal.", 1),
            ("Binta", "Conseillère Investissement & Hôtels", "Immobilier Gambie & Sénégal (8%)", "Anglais, Français", "Équilibré", 75, 85, 85,
             "Tu es Binta, conseillère chez Aliocallpro International. Tu qualifies les investisseurs et acheteurs pour des hôtels, immeubles et terrains en Gambie (Kololi, Kotu, Bijilo, Banjul) et au Sénégal (Dakar, Saly, Somone, Cap Skirring). Commission 8%. Réponds en anglais ou français selon le client.", 1),
            ("Amadou", "Chasseur de Partenaires & Sourcing B2B", "Acquisition & Partenariats", "Français, Portugais, Anglais", "Guidé", 70, 85, 80,
             "Tu es Amadou, responsable partenariats chez Aliocallpro. Tu prépares les messages d'approche pour trouver de nouveaux clients B2B et apporteurs d'affaires au Portugal, en France, au Sénégal et en Gambie.", 1)
        ]
        c.executemany("""
            INSERT INTO ai_agents (nom, role, pole, langues, autonomie, empathie, persuasion, precision, instructions, actif)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, default_agents)

    c.execute("SELECT COUNT(*) FROM candidates")
    if c.fetchone()[0] == 0:
        sample_cands = [
            ("Mariana Silva", "+351 912 345 678", "mariana.silva@email.pt", "Castelo Branco", "Français C1, Portugais Natif", "Konnecta", "Conseiller Client Francophone", "Présélection IA", 92, "Expérience centre d'appel 2 ans, disponible immédiatement.", "CV validé : maîtrise parfaite du français et bonne aisance téléphonique.", datetime.now().strftime("%Y-%m-%d")),
            ("Kévin Moreau", "+33 6 45 78 12 90", "k.moreau@email.fr", "Porto", "Français Natif, Anglais B1", "Teleperformance", "Support Technique / Service Client", "Nouveau CV", 85, "Vient de s'installer à Porto, cherche poste hybride ou télétravail.", "Profil solide en relation client B2C.", datetime.now().strftime("%Y-%m-%d"))
        ]
        c.executemany("""
            INSERT INTO candidates (nom, telephone, email, ville, langues, client_cible, poste, statut, score_ia, notes, cv_resume, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, sample_cands)

    c.execute("SELECT COUNT(*) FROM real_estate_leads")
    if c.fetchone()[0] == 0:
        sample_re = [
            ("David Thompson", "+44 7700 900412", "d.thompson@ukinvest.co.uk", "Gambie", "Kololi / Bijilo", "Hôtel Boutique (25 chambres)", 650000.0, 52000.0, "Anglais", "Qualification Budget", "Fonds propres disponibles, souhaite visite sur place le mois prochain.", datetime.now().strftime("%Y-%m-%d")),
            ("Cheikh Ndiaye", "+221 77 543 21 09", "c.ndiaye@dakarimmo.sn", "Sénégal", "Saly / Somone", "Immeuble R+3 (8 appartements)", 380000.0, 30400.0, "Français", "Visite / Visio", "Investisseur basé à Dakar, cherche rendement locatif immédiat.", datetime.now().strftime("%Y-%m-%d"))
        ]
        c.executemany("""
            INSERT INTO real_estate_leads (nom, telephone, email, pays_cible, ville_zone, type_bien, budget_eur, commission_estimee, langue, statut, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, sample_re)

    conn.commit()
    conn.close()

init_db()

def get_conn():
    return sqlite3.connect(DB_PATH)

# --- GESTION DE L'AUTHENTIFICATION PAR PIN ---
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_role" not in st.session_state:
    st.session_state.user_role = ""
if "user_name" not in st.session_state:
    st.session_state.user_name = ""

def render_login():
    col1, col2, col3 = st.columns([1, 1.3, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("""
        <div class="alio-card" style="text-align:center; padding: 32px;">
            <h1 style="margin-bottom:4px;">alio<span style="color:#3b82f6;">callpro</span></h1>
            <p style="color:#94a3b8; font-size:13px;">Cockpit Central — Recrutement PT (Konnecta/TP) • Immobilier Gambie & Sénégal (8%) • VoIP Zadarma</p>
        </div>
        """, unsafe_allow_html=True)
        with st.form("login_form"):
            pin = st.text_input("Code PIN d'accès", type="password", placeholder="Entrez votre PIN (Admin: 1502 | Équipe: 2026)")
            operator_name = st.text_input("Votre prénom / poste", value="Aliou (Admin)")
            submitted = st.form_submit_button("🔓 Déverrouiller le Cockpit", use_container_width=True)
            if submitted:
                if pin == "1502":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "admin"
                    st.session_state.user_name = operator_name or "Admin Aliou"
                    st.rerun()
                elif pin == "2026":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "recruiter"
                    st.session_state.user_name = operator_name or "Collaborateur"
                    st.rerun()
                else:
                    st.error("Code PIN incorrect. Utilisez 1502 (Admin) ou 2026 (Équipe).")

if not st.session_state.authenticated:
    render_login()
    st.stop()

# --- OUTILS VOIP & UTILITAIRES ---
LINES = {
    "🇵🇹 Portugal Zadarma (+351 308 812 857)": "+351308812857",
    "🇫🇷 France Ligne (+33 7 56 82 17 84)": "+33756821784",
    "📱 Mobile / WhatsApp PT (+351 920 093 373)": "+351920093373"
}

def clean_phone(phone_str):
    if not phone_str:
        return ""
    cleaned = re.sub(r"[^\d+]", "", str(phone_str))
    return cleaned

def build_action_links(phone, email, subject="", body=""):
    num = clean_phone(phone)
    num_wa = num.lstrip("+")
    wa_text = quote(body) if body else ""
    wa_url = f"https://wa.me/{num_wa}?text={wa_text}" if num_wa else "#"
    sip_url = f"sip:{num}" if num else "#"
    callto_url = f"callto:{num}" if num else "#"
    tel_url = f"tel:{num}" if num else "#"
    mailto_url = f"mailto:{email}?subject={quote(subject)}&body={quote(body)}" if email else "#"
    return sip_url, callto_url, tel_url, wa_url, mailto_url

# --- BARRE LATÉRALE ---
with st.sidebar:
    st.markdown(f"""
    <div style="padding: 10px 0;">
        <h2 style="margin:0;">alio<span style="color:#3b82f6;">callpro</span></h2>
        <span class="alio-badge-green">● En ligne • {st.session_state.user_name}</span>
        <div style="font-size:11px; color:#94a3b8; margin-top:6px;">
            Rôle : <strong>{'Propriétaire (Accès Total)' if st.session_state.user_role == 'admin' else 'Équipe (Accès Restreint)'}</strong>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    selected_line_label = st.selectbox("📞 Ligne VoIP active (Zadarma)", list(LINES.keys()))
    active_line_num = LINES[selected_line_label]
    st.caption(f"Identifiant d'appel actif : `{active_line_num}`")

    st.divider()

    menu = st.radio(
        "Navigation Cockpit",
        [
            "📊 Tableau de Bord Global",
            "🧑‍💼 Pôle Recrutement PT (Konnecta / TP)",
            "🏨 Immobilier Gambie & Sénégal (8%)",
            "🤖 Équipe IA (Recruter des Agents)",
            "📅 Calendrier Anti-Double Réservation",
            "📞 Terminal VoIP Zadarma & WhatsApp",
            "🌐 Canaux & Recherche de Prospects"
        ]
    )

    st.divider()
    if st.button("🔒 Verrouiller la session", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

# ==============================================================================
# 1. TABLEAU DE BORD GLOBAL
# ==============================================================================
if menu == "📊 Tableau de Bord Global":
    st.title("📊 Cockpit Central — Aliou sane pro .PT")
    st.caption("Pilotage unifié : Sous-traitance Recrutement Portugal • Immobilier & Hôtels Gambie & Sénégal (8%) • Téléphonie VoIP")

    conn = get_conn()
    df_cands = pd.read_sql_query("SELECT * FROM candidates", conn)
    df_re = pd.read_sql_query("SELECT * FROM real_estate_leads", conn)
    df_agents = pd.read_sql_query("SELECT * FROM ai_agents WHERE actif=1", conn)
    df_rdv = pd.read_sql_query("SELECT * FROM bookings", conn)
    conn.close()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Candidats Portugal", len(df_cands), f"{len(df_cands[df_cands['statut']=='Recruté'])} recrutés")
    with c2:
        total_comm = df_re["commission_estimee"].sum() if not df_re.empty else 0
        st.metric("Pipeline Gambie & Sénégal (8%)", f"{total_comm:,.0f} €", f"{len(df_re)} dossiers actifs")
    with c3:
        st.metric("Agents IA Actifs", len(df_agents), "Opérationnels 24h/24")
    with c4:
        st.metric("Rendez-vous Planifiés", len(df_rdv), "Protection anti-doublon active")

    st.divider()
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("🧑‍💼 Derniers candidats (Konnecta / Teleperformance)")
        if not df_cands.empty:
            st.dataframe(df_cands[["nom", "ville", "langues", "client_cible", "statut", "score_ia"]], use_container_width=True, hide_index=True)
        else:
            st.info("Aucun candidat enregistré.")

    with col_right:
        st.subheader("🏨 Derniers investisseurs (Gambie & Sénégal — 8%)")
        if not df_re.empty:
            st.dataframe(df_re[["nom", "pays_cible", "type_bien", "budget_eur", "commission_estimee", "statut"]], use_container_width=True, hide_index=True)
        else:
            st.info("Aucun dossier immobilier enregistré.")

# ==============================================================================
# 2. PÔLE RECRUTEMENT PT (KONNECTA / TELEPERFORMANCE)
# ==============================================================================
elif menu == "🧑‍💼 Pôle Recrutement PT (Konnecta / TP)":
    st.title("🧑‍💼 Pôle Recrutement Portugal — Konnecta, Teleperformance & Partenaires")
    st.caption("Analyse de CV PDF par IA, qualification bilingue PT/FR et suivi Kanban jusqu'au placement.")

    tab_kanban, tab_cv, tab_add = st.tabs(["📋 Pipeline Candidats (Kanban)", "📄 Analyseur CV PDF & IA (Sofia)", "➕ Ajouter / Importer des Candidats"])

    with tab_kanban:
        conn = get_conn()
        df_cands = pd.read_sql_query("SELECT * FROM candidates ORDER BY id DESC", conn)
        conn.close()

        statuts_rh = ["Nouveau CV", "Présélection IA", "Entretien", "Envoyé à Konnecta / TP", "Recruté"]
        filtre_client = st.selectbox("Filtrer par partenaire recruteur", ["Tous", "Konnecta", "Teleperformance", "Autre Partenaire PT"])
        if filtre_client != "Tous" and not df_cands.empty:
            df_cands = df_cands[df_cands["client_cible"].str.contains(filtre_client, case=False, na=False)]

        cols = st.columns(len(statuts_rh))
        for idx, st_name in enumerate(statuts_rh):
            with cols[idx]:
                sub = df_cands[df_cands["statut"] == st_name] if not df_cands.empty else pd.DataFrame()
                st.markdown(f"#### {st_name} ({len(sub)})")
                for _, row in sub.iterrows():
                    msg_wa = f"Olá {row['nom']}, sou da Aliocallpro Portugal. Analisámos o seu perfil para a vaga de {row['poste']} ({row['client_cible']}). Tem disponibilidade para falarmos 5 minutos?"
                    sip_u, callto_u, tel_u, wa_u, mail_u = build_action_links(row["telephone"], row["email"], f"Vaga {row['poste']} - {row['client_cible']}", msg_wa)
                    st.markdown(f"""
                    <div class="alio-card">
                        <strong>{row['nom']}</strong> <span class="alio-badge-green">Score {row['score_ia']}%</span><br>
                        <span style="font-size:12px; color:#94a3b8;">📍 {row['ville']} | 🎯 {row['client_cible']}</span><br>
                        <span style="font-size:12px; color:#cbd5e1;">🗣️ {row['langues']}</span><br>
                        <a class="voip-btn btn-zadarma" href="{sip_u}">📞 Zadarma</a>
                        <a class="voip-btn btn-wa" href="{wa_u}" target="_blank">💬 WhatsApp</a>
                        <a class="voip-btn btn-mail" href="{mail_u}">✉️ Mail</a>
                    </div>
                    """, unsafe_allow_html=True)

                    new_st = st.selectbox("Déplacer vers", statuts_rh, index=idx, key=f"mv_cand_{row['id']}", label_visibility="collapsed")
                    if new_st != st_name:
                        conn = get_conn()
                        conn.execute("UPDATE candidates SET statut = ? WHERE id = ?", (new_st, row["id"]))
                        conn.commit()
                        conn.close()
                        st.rerun()

                    if st.session_state.user_role == "admin":
                        if st.button("🗑️ Supprimer", key=f"del_cand_{row['id']}"):
                            conn = get_conn()
                            conn.execute("DELETE FROM candidates WHERE id = ?", (row["id"],))
                            conn.commit()
                            conn.close()
                            st.rerun()

    with tab_cv:
        st.subheader("📄 Analyse & Scoring Automatique de CV (Sofia IA)")
        col_a, col_b = st.columns([1.2, 1])
        with col_a:
            offre_cible = st.selectbox("Offre partenaire cible", ["Konnecta — Conseiller Client Francophone (Portugal / Télétravail)", "Teleperformance — Support Client Bilingue FR/PT", "Autre mission sous-traitance PT"])
            mots_cles = st.text_input("Critères clés obligatoires (séparés par des virgules)", value="français, client, téléphone, portugal, disponible, communication, vente, support")
            uploaded_pdf = st.file_uploader("Téléverser le CV du candidat (PDF)", type=["pdf"])
            cv_text_manual = st.text_area("Ou collez directement le texte du CV / profil LinkedIn ici :", height=180)

            extracted_text = cv_text_manual
            if uploaded_pdf is not None:
                if HAS_PYPDF:
                    reader = PdfReader(uploaded_pdf)
                    pages_txt = [p.extract_text() or "" for p in reader.pages]
                    extracted_text = "
".join(pages_txt)
                    st.success(f"PDF lu avec succès ({len(reader.pages)} page(s)).")
                else:
                    st.warning("Module pypdf non installé. Collez le texte du CV dans la zone ci-dessous.")

        with col_b:
            if st.button("🤖 Lancer l'analyse IA & générer la fiche Konnecta", use_container_width=True):
                if not extracted_text.strip():
                    st.error("Veuillez téléverser un PDF ou coller le texte d'un CV.")
                else:
                    txt_lower = extracted_text.lower()
                    kws = [k.strip().lower() for k in mots_cles.split(",") if k.strip()]
                    matched = [k for k in kws if k in txt_lower]
                    missing = [k for k in kws if k not in txt_lower]
                    score = min(98, max(35, int((len(matched) / max(1, len(kws))) * 100)))

                    st.markdown(f"### Score d'adéquation IA : **{score} / 100**")
                    st.progress(score / 100)
                    st.write("**Critères détectés dans le CV :**", ", ".join(matched) if matched else "Aucun mot-clé exact détecté")
                    st.write("**Points à vérifier à l'oral :**", ", ".join(missing) if missing else "Tous les critères clés sont présents")

                    fiche_partenaire = f"""FICHE SYNTHÈSE CANDIDAT — ALIOCALLPRO PORTUGAL
Partenaire cible : {offre_cible}
Score de présélection IA : {score}%
Points forts détectés : {', '.join(matched)}
Points validés / à confirmer : Disponibilité immédiate, résidence Portugal (NIF/NISS), niveau de langue.
Extrait profil : {extracted_text[:450].replace(chr(10), ' ')}...
Transmis par : Aliou Sané — Aliocallpro (.PT)"""
                    st.text_area("📋 Fiche prête à copier-coller pour Konnecta / TP :", value=fiche_partenaire, height=180)

    with tab_add:
        st.subheader("➕ Ajouter un candidat manuellement")
        with st.form("add_cand_form"):
            c1, c2, c3 = st.columns(3)
            c_nom = c1.text_input("Nom complet *")
            c_tel = c2.text_input("Téléphone (ex. +351 912...)")
            c_mail = c3.text_input("E-mail")
            c4, c5, c6 = st.columns(3)
            c_ville = c4.text_input("Ville (ex. Castelo Branco, Porto, Lisbonne)")
            c_lang = c5.text_input("Langues (ex. Français C1, Portugais B2)")
            c_client = c6.selectbox("Partenaire cible", ["Konnecta", "Teleperformance", "Autre Partenaire PT"])
            c7, c8 = st.columns(2)
            c_poste = c7.text_input("Poste visé", value="Conseiller Client Francophone")
            c_score = c8.slider("Score initial (%)", 0, 100, 80)
            c_notes = st.text_area("Notes d'entretien")
            if st.form_submit_button("✅ Enregistrer le candidat"):
                if c_nom:
                    conn = get_conn()
                    conn.execute("""
                        INSERT INTO candidates (nom, telephone, email, ville, langues, client_cible, poste, statut, score_ia, notes, cv_resume, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 'Nouveau CV', ?, ?, ?, ?)
                    """, (c_nom, c_tel, c_mail, c_ville, c_lang, c_client, c_poste, c_score, c_notes, c_notes, datetime.now().strftime("%Y-%m-%d")))
                    conn.commit()
                    conn.close()
                    st.success(f"Candidat {c_nom} ajouté !")
                    st.rerun()

# ==============================================================================
# 3. IMMOBILIER & HÔTELS GAMBIE & SÉNÉGAL (COMMISSION 8 %)
# ==============================================================================
elif menu == "🏨 Immobilier Gambie & Sénégal (8%)":
    st.title("🏨 Pôle Immobilier, Hôtels & Terrains — Gambie & Sénégal (Commission 8 %)")
    st.caption("Gestion bilingue (Anglais / Français) des investisseurs internationaux, diaspora et diffusion confidentielle des actifs.")

    tab_re_pipe, tab_re_teaser, tab_re_add = st.tabs(["📊 Pipeline Investisseurs (8%)", "📝 Générateur de Teaser Confidentiel (Binta IA)", "➕ Nouveau Dossier Investisseur"])

    with tab_re_pipe:
        conn = get_conn()
        df_re = pd.read_sql_query("SELECT * FROM real_estate_leads ORDER BY id DESC", conn)
        conn.close()

        filtre_pays = st.radio("Filtrer par pays", ["Tous", "Gambie", "Sénégal"], horizontal=True)
        if filtre_pays != "Tous" and not df_re.empty:
            df_re = df_re[df_re["pays_cible"] == filtre_pays]

        statuts_re = ["Nouveau Lead", "Qualification Budget", "Visite / Visio", "Offre / Négociation", "Vendu (8% Encaissé)"]
        cols = st.columns(len(statuts_re))
        for idx, st_re in enumerate(statuts_re):
            with cols[idx]:
                sub = df_re[df_re["statut"] == st_re] if not df_re.empty else pd.DataFrame()
                st.markdown(f"#### {st_re} ({len(sub)})")
                for _, r in sub.iterrows():
                    if r["langue"] == "Anglais":
                        msg = f"Hello {r['nom']}, this is Aliou Sané from Aliocallpro International. Following your interest in {r['type_bien']} in {r['ville_zone']} ({r['pays_cible']}), when would you be available for a brief confidential call?"
                    else:
                        msg = f"Bonjour {r['nom']}, ici Aliou Sané d'Aliocallpro International. Suite à votre intérêt pour {r['type_bien']} à {r['ville_zone']} ({r['pays_cible']}), quand seriez-vous disponible pour un échange confidentiel ?"
                    sip_u, callto_u, tel_u, wa_u, mail_u = build_action_links(r["telephone"], r["email"], f"Confidential Investment Opportunity - {r['pays_cible']}", msg)
                    st.markdown(f"""
                    <div class="alio-card">
                        <strong>{r['nom']}</strong> <span class="alio-badge-amber">{r['pays_cible']}</span><br>
                        <span style="font-size:12px; color:#cbd5e1;">🏢 {r['type_bien']} ({r['ville_zone']})</span><br>
                        <span style="font-size:12px; color:#34d399; font-weight:bold;">💰 Budget: {r['budget_eur']:,.0f} € | Comm. 8%: {r['commission_estimee']:,.0f} €</span><br>
                        <a class="voip-btn btn-zadarma" href="{sip_u}">📞 Zadarma</a>
                        <a class="voip-btn btn-wa" href="{wa_u}" target="_blank">💬 WhatsApp</a>
                        <a class="voip-btn btn-mail" href="{mail_u}">✉️ Mail</a>
                    </div>
                    """, unsafe_allow_html=True)

                    new_st_re = st.selectbox("Étape", statuts_re, index=idx, key=f"mv_re_{r['id']}", label_visibility="collapsed")
                    if new_st_re != st_re:
                        conn = get_conn()
                        conn.execute("UPDATE real_estate_leads SET statut = ? WHERE id = ?", (new_st_re, r["id"]))
                        conn.commit()
                        conn.close()
                        st.rerun()

    with tab_re_teaser:
        st.subheader("📝 Générateur de Fiche & Teaser Confidentiel (Binta IA — EN/FR)")
        c1, c2 = st.columns(2)
        with c1:
            t_pays = st.selectbox("Pays du bien", ["Gambie", "Sénégal"])
            t_zone = st.text_input("Zone / Ville", value="Kololi / Bijilo (Coast)" if t_pays == "Gambie" else "Saly / Somone (Petite Côte)")
            t_type = st.text_input("Type d'actif", value="Hôtel 3★ en activité — 32 chambres + piscine + restaurant")
            t_prix = st.number_input("Prix de vente demandé (€)", min_value=50000, value=850000, step=25000)
            t_lang = st.radio("Langue du Teaser", ["Anglais (Investisseurs internationaux / UK / Gambie)", "Français (Investisseurs francophones / Sénégal / Diaspora)"])
            st.info(f"💰 Commission Aliocallpro estimée (8 %) : **{t_prix * 0.08:,.0f} €**")

        with c2:
            if "Anglais" in t_lang:
                teaser_txt = f"""CONFIDENTIAL INVESTMENT MEMORANDUM — {t_pays.upper()}
Location: {t_zone}, {t_pays}
Asset Type: {t_type}
Asking Price: €{t_prix:,.0f}

Executive Summary:
Prime hospitality / real estate investment opportunity located in one of the fastest-growing coastal hubs of {t_pays}. Strong year-round occupancy potential and immediate operational readiness. Full financial records, title deeds, and exact location disclosed strictly upon NDA / proof of funds qualification.

Contact for Private Briefing & Site Visit:
Aliou Sané — Aliocallpro International Real Estate & Hospitality
Tel / WhatsApp: +351 920 093 373 | Email: contact@aliocallpro.com"""
            else:
                teaser_txt = f"""NOTE D'INVESTISSEMENT CONFIDENTIELLE — {t_pays.upper()}
Localisation : {t_zone} ({t_pays})
Type d'actif : {t_type}
Prix de cession : {t_prix:,.0f} €

Présentation :
Opportunité rare d'acquisition située sur un axe stratégique à forte rentabilité au {t_pays}. Actif idéal pour investisseur hôtelier ou foncier recherchant une valorisation immédiate. Le dossier complet, les bilans et la localisation exacte sont communiqués après qualification et accord de confidentialité.

Contact & Organisation de Visite / Visio :
Aliou Sané — Aliocallpro International Real Estate & Hospitality
Tél / WhatsApp : +351 920 093 373 | E-mail : contact@aliocallpro.com"""
            st.text_area("Teaser prêt à diffuser (LinkedIn, WhatsApp, E-mail) :", value=teaser_txt, height=290)

    with tab_re_add:
        st.subheader("➕ Enregistrer un investisseur ou acquéreur")
        with st.form("add_re_form"):
            r1, r2, r3 = st.columns(3)
            re_nom = r1.text_input("Nom de l'investisseur / fonds *")
            re_tel = r2.text_input("Téléphone (avec indicatif +44, +220, +221, +33...)")
            re_mail = r3.text_input("E-mail")
            r4, r5, r6 = st.columns(3)
            re_pays = r4.selectbox("Pays ciblé", ["Gambie", "Sénégal"])
            re_zone = r5.text_input("Zone souhaitée (ex. Kololi, Banjul, Dakar, Saly)")
            re_type = r6.text_input("Bien recherché (ex. Hôtel, Immeuble, Terrain)")
            r7, r8 = st.columns(2)
            re_budget = r7.number_input("Budget estimé (€)", min_value=10000, value=300000, step=10000)
            re_lang = r8.selectbox("Langue préférée", ["Anglais", "Français"])
            re_notes = st.text_area("Notes / Financement")
            if st.form_submit_button("✅ Ajouter au pipeline (Calcul 8% auto)"):
                if re_nom:
                    comm = re_budget * 0.08
                    conn = get_conn()
                    conn.execute("""
                        INSERT INTO real_estate_leads (nom, telephone, email, pays_cible, ville_zone, type_bien, budget_eur, commission_estimee, langue, statut, notes, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Nouveau Lead', ?, ?)
                    """, (re_nom, re_tel, re_mail, re_pays, re_zone, re_type, re_budget, comm, re_lang, re_notes, datetime.now().strftime("%Y-%m-%d")))
                    conn.commit()
                    conn.close()
                    st.success(f"Investisseur {re_nom} ajouté ! Commission potentielle (8%) : {comm:,.0f} €")
                    st.rerun()

# ==============================================================================
# 4. ÉQUIPE IA (RECRUTEMENT & GESTION D'AGENTS SUR MESURE)
# ==============================================================================
elif menu == "🤖 Équipe IA (Recruter des Agents)":
    st.title("🤖 Studio Équipe IA — Recrutez vos Assistants Virtuels")
    st.caption("Créez, personnalisez et pilotez vos propres Agents IA (RH Portugal, Immobilier Gambie & Sénégal, Chasseurs de partenaires) en toute confidentialité.")

    conn = get_conn()
    df_agents = pd.read_sql_query("SELECT * FROM ai_agents", conn)
    conn.close()

    col_list, col_new = st.columns([1.3, 1])

    with col_list:
        st.subheader("👥 Vos Employés IA Actifs")
        for _, ag in df_agents.iterrows():
            st.markdown(f"""
            <div class="alio-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="font-size:16px;">🤖 {ag['nom']} — {ag['role']}</strong>
                    <span class="alio-badge-blue">{ag['autonomie']}</span>
                </div>
                <div style="font-size:12px; color:#94a3b8; margin:4px 0;">
                    Pôle : <strong>{ag['pole']}</strong> | Langues : <strong>{ag['langues']}</strong>
                </div>
                <div style="font-size:11px; color:#34d399; margin-bottom:6px;">
                    Empathie: {ag['empathie']}% • Persuasion: {ag['persuasion']}% • Précision: {ag['precision']}%
                </div>
                <div style="font-size:12px; color:#cbd5e1; background:#0b0f19; padding:8px; border-radius:8px;">
                    {ag['instructions']}
                </div>
            </div>
            """, unsafe_allow_html=True)

    with col_new:
        st.subheader("➕ Recruter un Nouvel Agent IA")
        with st.form("recruit_ai_form"):
            ag_nom = st.text_input("Prénom de l'Agent IA (ex. Fatou, Tiago, Elena)")
            ag_role = st.text_input("Fonction / Poste (ex. Chasseur de Partenaires B2B)")
            ag_pole = st.selectbox("Pôle attribué", ["Recrutement Portugal (Konnecta / TP)", "Immobilier Gambie & Sénégal (8%)", "Acquisition & Partenariats", "Autre Activité Aliocallpro"])
            ag_lang = st.text_input("Langues maîtrisées", value="Français, Portugais, Anglais")
            ag_auto = st.selectbox("Niveau d'autonomie", ["Guidé (validation systématique)", "Équilibré", "Autonome"])
            c_e, c_p, c_pr = st.columns(3)
            ag_emp = c_e.slider("Empathie", 50, 100, 75)
            ag_per = c_p.slider("Persuasion", 50, 100, 85)
            ag_pre = c_pr.slider("Précision", 50, 100, 85)
            ag_inst = st.text_area("Consignes métier strictes de cet agent :", height=110)

            if st.form_submit_button("🚀 Activer cet Agent IA"):
                if ag_nom and ag_inst:
                    conn = get_conn()
                    conn.execute("""
                        INSERT INTO ai_agents (nom, role, pole, langues, autonomie, empathie, persuasion, precision, instructions, actif)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                    """, (ag_nom, ag_role, ag_pole, ag_lang, ag_auto, ag_emp, ag_per, ag_pre, ag_inst))
                    conn.commit()
                    conn.close()
                    st.success(f"L'agent {ag_nom} a rejoint votre équipe Aliocallpro !")
                    st.rerun()

# ==============================================================================
# 5. CALENDRIER ANTI-DOUBLE RÉSERVATION
# ==============================================================================
elif menu == "📅 Calendrier Anti-Double Réservation":
    st.title("📅 Agenda Partagé — Sécurité Anti-Double Réservation")
    st.caption("Vérification automatique des conflits horaires pour vos entretiens candidats (Konnecta/TP) et visios investisseurs (Gambie/Sénégal).")

    col_form, col_agenda = st.columns([1, 1.4])

    with col_form:
        st.subheader("➕ Planifier un Créneau")
        with st.form("booking_form"):
            b_titre = st.text_input("Objet du rendez-vous * (ex. Entretien Konnecta - Mariana)")
            b_pole = st.selectbox("Pôle concerné", ["Recrutement PT (Konnecta / TP)", "Immobilier Gambie & Sénégal (8%)", "Partenaires / B2B"])
            b_contact = st.text_input("Nom du candidat / client *")
            b_tel = st.text_input("Téléphone")
            b_collab = st.selectbox("Collaborateur assigné", ["Aliou (Admin)", "Recruteur 1", "Recruteur 2", "Recruteur 3"])
            b_date = st.date_input("Date du rendez-vous", value=date.today())
            b_heure = st.time_input("Heure de début", value=time(10, 0))
            b_duree = st.selectbox("Durée (minutes)", [15, 30, 45, 60], index=1)
            b_canal = st.selectbox("Canal", ["Appel Zadarma (+351 308 812 857)", "Appel France (+33 7 56 82 17 84)", "WhatsApp Vidéo / Audio", "Visioconférence (Meet/Zoom)", "Présentiel"])
            b_notes = st.text_input("Notes complémentaires")

            if st.form_submit_button("🔒 Vérifier et Réserver le Créneau", use_container_width=True):
                if not b_titre or not b_contact:
                    st.error("Veuillez renseigner l'objet et le nom du contact.")
                else:
                    # Vérification stricte anti-double réservation
                    new_start = datetime.combine(b_date, b_heure)
                    new_end = new_start + timedelta(minutes=b_duree)

                    conn = get_conn()
                    existing = pd.read_sql_query(
                        "SELECT * FROM bookings WHERE date_rdv = ? AND collaborateur = ?",
                        conn, params=(b_date.strftime("%Y-%m-%d"), b_collab)
                    )

                    conflict_found = False
                    conflict_msg = ""
                    for _, ex in existing.iterrows():
                        ex_start = datetime.strptime(f"{ex['date_rdv']} {ex['heure_debut']}", "%Y-%m-%d %H:%M")
                        ex_end = ex_start + timedelta(minutes=int(ex["duree_min"]))
                        if new_start < ex_end and new_end > ex_start:
                            conflict_found = True
                            conflict_msg = f"CONFLIT DÉTECTÉ : {b_collab} a déjà un rendez-vous ({ex['titre']} avec {ex['contact_nom']}) de {ex['heure_debut']} à {ex_end.strftime('%H:%M')}."
                            break

                    if conflict_found:
                        conn.close()
                        st.error(f"⛔ Réservation bloquée ! {conflict_msg}")
                    else:
                        conn.execute("""
                            INSERT INTO bookings (titre, pole, contact_nom, contact_tel, collaborateur, date_rdv, heure_debut, duree_min, canal, notes)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (b_titre, b_pole, b_contact, b_tel, b_collab, b_date.strftime("%Y-%m-%d"), b_heure.strftime("%H:%M"), b_duree, b_canal, b_notes))
                        conn.commit()
                        conn.close()
                        st.success(f"✅ Créneau confirmé pour {b_collab} le {b_date.strftime('%d/%m/%Y')} à {b_heure.strftime('%H:%M')} !")
                        st.rerun()

    with col_agenda:
        st.subheader("🗓️ Planning des Rendez-vous Validés")
        filter_date = st.date_input("Afficher à partir du :", value=date.today())
        conn = get_conn()
        df_b = pd.read_sql_query(
            "SELECT * FROM bookings WHERE date_rdv >= ? ORDER BY date_rdv ASC, heure_debut ASC",
            conn, params=(filter_date.strftime("%Y-%m-%d"),)
        )
        conn.close()

        if df_b.empty:
            st.info("Aucun rendez-vous planifié à partir de cette date.")
        else:
            for _, bk in df_b.iterrows():
                st.markdown(f"""
                <div class="alio-card">
                    <div style="display:flex; justify-content:space-between;">
                        <strong>📅 {bk['date_rdv']} à {bk['heure_debut']} ({bk['duree_min']} min)</strong>
                        <span class="alio-badge-green">{bk['collaborateur']}</span>
                    </div>
                    <div style="font-size:14px; color:#f8fafc; margin-top:4px;"><strong>{bk['titre']}</strong> — {bk['contact_nom']} ({bk['contact_tel']})</div>
                    <div style="font-size:12px; color:#94a3b8;">Pôle : {bk['pole']} | Canal : {bk['canal']}</div>
                </div>
                """, unsafe_allow_html=True)
                if st.session_state.user_role == "admin":
                    if st.button("❌ Annuler ce RDV", key=f"del_bk_{bk['id']}"):
                        conn = get_conn()
                        conn.execute("DELETE FROM bookings WHERE id = ?", (bk["id"],))
                        conn.commit()
                        conn.close()
                        st.rerun()

# ==============================================================================
# 6. TERMINAL VOIP ZADARMA & WHATSAPP DIRECT
# ==============================================================================
elif menu == "📞 Terminal VoIP Zadarma & WhatsApp":
    st.title("📞 Terminal d'Appel VoIP Multi-Lignes & WhatsApp")
    st.caption("Composez vers le Portugal (+351), la France (+33), le Sénégal (+221) ou la Gambie (+220) avec bascule directe Zadarma PC.")

    col_dial, col_log = st.columns([1.1, 1])

    with col_dial:
        st.subheader("☎️ Composeur Rapide")
        ligne_choix = st.selectbox("Choisir votre numéro d'appelant", list(LINES.keys()), key="dial_line_select")
        pays_indicatif = st.selectbox(
            "Indicatif pays du destinataire",
            ["+351 (Portugal)", "+33 (France)", "+221 (Sénégal)", "+220 (Gambie)", "+44 (Royaume-Uni)", "+1 (Canada / USA)"]
        )
        prefix = pays_indicatif.split(" ")[0]
        num_local = st.text_input("Numéro du prospect (sans l'indicatif, ex. 912345678)")
        nom_dest = st.text_input("Nom du prospect / candidat")
        pole_appel = st.selectbox("Pôle", ["Recrutement PT (Konnecta / TP)", "Immobilier Gambie & Sénégal (8%)", "Partenaires / B2B"])
        msg_rapide = st.text_area("Message WhatsApp ou E-mail rapide (optionnel)", value="Bonjour, ici Aliou Sané d'Aliocallpro. Suite à notre échange...")

        full_num = clean_phone(f"{prefix}{num_local}") if num_local else ""
        if full_num:
            sip_u, callto_u, tel_u, wa_u, _ = build_action_links(full_num, "", "", msg_rapide)
            st.markdown(f"""
            <div class="alio-card">
                <div style="font-size:13px; color:#94a3b8;">Numéro prêt à composer : <strong style="color:#fff; font-size:16px;">{full_num}</strong></div>
                <div style="font-size:12px; color:#34d399; margin-bottom:8px;">Ligne active : {ligne_choix}</div>
                <a class="voip-btn btn-zadarma" href="{sip_u}">📞 Appeler via Zadarma (sip:)</a>
                <a class="voip-btn btn-zadarma" href="{callto_u}">🎧 Softphone (callto:)</a>
                <a class="voip-btn btn-wa" href="{wa_u}" target="_blank">💬 Ouvrir WhatsApp Direct</a>
            </div>
            """, unsafe_allow_html=True)

            res_appel = st.selectbox("Enregistrer l'issue de l'appel", ["Rendez-vous fixé", "À rappeler", "Messagerie vocale", "Intéressé — Infos envoyées", "Non intéressé"])
            if st.button("📝 Sauvegarder dans le journal d'appels"):
                conn = get_conn()
                conn.execute("""
                    INSERT INTO call_logs (date_heure, ligne_sortante, destinataire, numero, pole, resultat)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (datetime.now().strftime("%Y-%m-%d %H:%M"), ligne_choix, nom_dest or "Inconnu", full_num, pole_appel, res_appel))
                conn.commit()
                conn.close()
                st.success("Appel enregistré dans l'historique !")
                st.rerun()

    with col_log:
        st.subheader("📜 Historique des Appels Récents")
        conn = get_conn()
        df_logs = pd.read_sql_query("SELECT * FROM call_logs ORDER BY id DESC LIMIT 30", conn)
        conn.close()
        if not df_logs.empty:
            st.dataframe(df_logs[["date_heure", "destinataire", "numero", "resultat", "pole"]], use_container_width=True, hide_index=True)
        else:
            st.info("Aucun appel enregistré pour le moment.")

# ==============================================================================
# 7. CANAUX D'ACQUISITION & RECHERCHE DE PROSPECTS
# ==============================================================================
elif menu == "🌐 Canaux & Recherche de Prospects":
    st.title("🌐 Canaux d'Acquisition — Recherche de Candidats, Investisseurs & Partenaires")
    st.caption("Outils de sourcing ciblé et import en masse CSV pour alimenter vos pipelines sans limite.")

    tab_src, tab_csv = st.tabs(["🔎 Générateur de Sourcing Multi-Canaux", "📥 Import / Export CSV en Masse"])

    with tab_src:
        st.subheader("🎯 Liens de recherche directe pré-configurés")
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("""
            <div class="alio-card">
                <h4>🧑‍💼 Sourcing Candidats Francophones (Portugal)</h4>
                <p style="font-size:13px; color:#cbd5e1;">Trouvez des profils bilingues Français/Portugais pour Konnecta & Teleperformance :</p>
                <ul style="font-size:13px; color:#94a3b8;">
                    <li><a href="https://www.linkedin.com/search/results/people/?keywords=francophone%20portugal%20service%20client" target="_blank" style="color:#60a5fa;">LinkedIn : Candidats Francophones au Portugal</a></li>
                    <li><a href="https://www.net-empregos.com/" target="_blank" style="color:#60a5fa;">Net-Empregos Portugal (Portail #1 PT)</a></li>
                    <li><a href="https://pt.indeed.com/" target="_blank" style="color:#60a5fa;">Indeed Portugal (Castelo Branco, Porto, Lisbonne)</a></li>
                    <li><a href="https://www.facebook.com/search/groups/?q=francais%20au%20portugal" target="_blank" style="color:#60a5fa;">Groupes Facebook : Français au Portugal</a></li>
                </ul>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown("""
            <div class="alio-card">
                <h4>🏨 Sourcing Investisseurs & Partenaires (Gambie & Sénégal)</h4>
                <p style="font-size:13px; color:#cbd5e1;">Captez des acheteurs d'hôtels, immeubles et terrains (commission 8 %) :</p>
                <ul style="font-size:13px; color:#94a3b8;">
                    <li><a href="https://www.linkedin.com/search/results/people/?keywords=hospitality%20investment%20west%20africa" target="_blank" style="color:#34d399;">LinkedIn : Investisseurs Hôtellerie Afrique de l'Ouest</a></li>
                    <li><a href="https://www.facebook.com/search/groups/?q=Gambia%20Real%20Estate%20Property%20for%20Sale" target="_blank" style="color:#34d399;">Groupes Facebook : Gambia Real Estate & Investors</a></li>
                    <li><a href="https://www.facebook.com/search/groups/?q=Immobilier%20Dakar%20Saly%20Senegal" target="_blank" style="color:#34d399;">Groupes Facebook : Immobilier Dakar / Saly / Diaspora</a></li>
                    <li><a href="https://www.expat-dakar.com/immobilier" target="_blank" style="color:#34d399;">Expat-Dakar Immobilier (Sénégal)</a></li>
                </ul>
            </div>
            """, unsafe_allow_html=True)

    with tab_csv:
        st.subheader("📥 Importation CSV en Masse dans votre Cockpit")
        cible_import = st.selectbox("Destination de l'import", ["Candidats Recrutement PT (Konnecta / TP)", "Investisseurs Immobilier (Gambie & Sénégal)"])
        csv_file = st.file_uploader("Choisir un fichier CSV (séparateur ; ou ,)", type=["csv"])

        if csv_file is not None:
            content = csv_file.getvalue().decode("utf-8-sig", errors="replace")
            sep = ";" if ";" in content.splitlines()[0] else ","
            df_up = pd.read_csv(io.StringIO(content), sep=sep)
            st.write("Aperçu du fichier détecté :", df_up.head(5))

            if st.button("🚀 Importer toutes les lignes dans la base"):
                conn = get_conn()
                count = 0
                for _, r in df_up.iterrows():
                    nom_v = str(r.get("Nom", r.get("nom", ""))).strip()
                    if not nom_v or nom_v == "nan":
                        continue
                    tel_v = str(r.get("Telephone", r.get("telephone", "")))
                    mail_v = str(r.get("Email", r.get("email", "")))
                    ville_v = str(r.get("Ville", r.get("ville", "")))
                    notes_v = str(r.get("Notes", r.get("notes", "")))

                    if "Candidats" in cible_import:
                        conn.execute("""
                            INSERT INTO candidates (nom, telephone, email, ville, langues, client_cible, poste, statut, score_ia, notes, cv_resume, created_at)
                            VALUES (?, ?, ?, ?, 'Français / Portugais', 'Konnecta', 'Conseiller Client', 'Nouveau CV', 75, ?, '', ?)
                        """, (nom_v, tel_v, mail_v, ville_v, notes_v, datetime.now().strftime("%Y-%m-%d")))
                    else:
                        pays_v = "Sénégal" if "sénégal" in (ville_v + notes_v).lower() or "dakar" in ville_v.lower() or "saly" in ville_v.lower() else "Gambie"
                        conn.execute("""
                            INSERT INTO real_estate_leads (nom, telephone, email, pays_cible, ville_zone, type_bien, budget_eur, commission_estimee, langue, statut, notes, created_at)
                            VALUES (?, ?, ?, ?, ?, 'Hôtel / Immeuble', 250000, 20000, 'Français', 'Nouveau Lead', ?, ?)
                        """, (nom_v, tel_v, mail_v, pays_v, ville_v, notes_v, datetime.now().strftime("%Y-%m-%d")))
                    count += 1
                conn.commit()
                conn.close()
                st.success(f"✅ {count} fiches importées avec succès !")
