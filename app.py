import streamlit as st
import pandas as pd
import io
import json
from datetime import datetime, date, time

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

st.markdown("""
<style>
    .stApp { background-color: #0b0f19; color: #f1f5f9; }
    .metric-card {
        background-color: #111827;
        border: 1px solid #1f2937;
        border-radius: 12px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .badge-green {
        background-color: rgba(16, 185, 129, 0.15);
        color: #34d399;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
    .badge-blue {
        background-color: rgba(37, 99, 235, 0.15);
        color: #60a5fa;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user_role" not in st.session_state:
    st.session_state.user_role = None

if "candidates" not in st.session_state:
    st.session_state.candidates = [
        {
            "id": "CAND-001",
            "nom": "Kévin Moreau",
            "telephone": "+351 912 345 678",
            "email": "kevin.moreau@email.com",
            "poste": "Conseiller Clientèle Francophone (Konnecta)",
            "ville": "Castelo Branco / Télétravail",
            "langues": "Français (C2), Portugais (B1)",
            "score": 92,
            "statut": "Présélection IA",
            "notes": "Disponible immédiatement, expérience centre d'appel 2 ans."
        },
        {
            "id": "CAND-002",
            "nom": "Mariana Silva",
            "telephone": "+351 963 789 012",
            "email": "mariana.silva@email.pt",
            "poste": "Support Technique Bilingue (Teleperformance)",
            "ville": "Porto",
            "langues": "Portugais (Natif), Français (B2), Anglais (B2)",
            "score": 88,
            "statut": "Entretien",
            "notes": "Très bon profil technique, entretien prévu demain."
        }
    ]

if "investors" not in st.session_state:
    st.session_state.investors = [
        {
            "id": "INV-001",
            "nom": "David Thompson",
            "telephone": "+44 7700 900077",
            "email": "d.thompson@investuk.co.uk",
            "pays_cible": "Gambie",
            "bien": "Boutique Hôtel 24 chambres — Kololi",
            "budget": 850000,
            "commission": 68000,
            "langue": "Anglais",
            "statut": "Visite / Visio",
            "notes": "Fonds propres disponibles, souhaite visite sur place."
        },
        {
            "id": "INV-002",
            "nom": "Cheikh Ndiaye",
            "telephone": "+221 77 650 12 34",
            "email": "c.ndiaye@groupe-dakar.sn",
            "pays_cible": "Sénégal",
            "bien": "Immeuble R+4 — Almadies / Dakar",
            "budget": 620000,
            "commission": 49600,
            "langue": "Français",
            "statut": "Qualification Budget",
            "notes": "Recherche rendement locatif immédiat."
        }
    ]

if "agents" not in st.session_state:
    st.session_state.agents = [
        {
            "nom": "Sofia — RH Konnecta & TP",
            "pole": "Recrutement Portugal",
            "langues": "Portugais / Français",
            "autonomie": "Équilibré",
            "consignes": "Qualifier les candidats pour Konnecta et Teleperformance (langues, disponibilité, localisation PT, expérience)."
        },
        {
            "nom": "Binta — Investissements Gambie & Sénégal",
            "pole": "Immobilier & Hôtels (8%)",
            "langues": "Anglais / Français",
            "autonomie": "Équilibré",
            "consignes": "Qualifier les investisseurs internationaux et diaspora pour hôtels, immeubles et terrains en Gambie et au Sénégal. Préserver la confidentialité des adresses."
        },
        {
            "nom": "Amadou — Sourcing Partenaires & Leads",
            "pole": "Acquisition & Prospection",
            "langues": "Français / Portugais / Anglais",
            "autonomie": "Supervisé",
            "consignes": "Préparer les campagnes d'approche B2B/B2C et structurer les listes de contacts."
        }
    ]

if "bookings" not in st.session_state:
    st.session_state.bookings = [
        {
            "id": "RDV-001",
            "titre": "Entretien Kévin Moreau (Konnecta)",
            "pole": "Recrutement PT",
            "date": str(date.today()),
            "heure": "10:00",
            "duree": 30,
            "contact": "+351 912 345 678",
            "assigne": "Admin Aliou"
        }
    ]

if "active_line" not in st.session_state:
    st.session_state.active_line = "+351 308 812 857"

def check_double_booking(target_date_str, target_time_str, duration_min):
    t_start = datetime.strptime(f"{target_date_str} {target_time_str}", "%Y-%m-%d %H:%M")
    t_end = t_start.timestamp() + (duration_min * 60)
    t_start_ts = t_start.timestamp()
    for b in st.session_state.bookings:
        if b["date"] == target_date_str:
            b_start = datetime.strptime(f"{b['date']} {b['heure']}", "%Y-%m-%d %H:%M")
            b_start_ts = b_start.timestamp()
            b_end_ts = b_start_ts + (b["duree"] * 60)
            if max(t_start_ts, b_start_ts) < min(t_end, b_end_ts):
                return True, b
    return False, None

def score_cv_text(text, keywords_str):
    if not text.strip():
        return 0, []
    text_low = text.lower()
    keywords = [k.strip().lower() for k in keywords_str.split(",") if k.strip()]
    if not keywords:
        return 75, []
    matched = [k for k in keywords if k in text_low]
    score = int((len(matched) / len(keywords)) * 100)
    return min(100, max(10, score)), matched

if not st.session_state.authenticated:
    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("## 🔒 aliocallpro — Cockpit Central")
        st.caption("Aliou sane pro .PT • Espace sécurisé Multi-Pôles (Recrutement PT & Immobilier Gambie/Sénégal)")
        pin = st.text_input("Code PIN d'accès", type="password", placeholder="Entrez votre code PIN (1502 ou 2026)")
        if st.button("Déverrouiller le Cockpit", type="primary", use_container_width=True):
            if pin == "1502":
                st.session_state.authenticated = True
                st.session_state.user_role = "Admin Aliou (Contrôle Total)"
                st.rerun()
            elif pin == "2026":
                st.session_state.authenticated = True
                st.session_state.user_role = "Recruteur / Collaborateur (Accès Restreint)"
                st.rerun()
            else:
                st.error("Code PIN invalide. Utilisez 1502 (Admin) ou 2026 (Équipe).")
        st.info("Contact : contact@aliocallpro.com | Lignes VoIP : +351 308 812 857 / +33 7 56 82 17 84")
    st.stop()

is_admin = "Admin" in st.session_state.user_role

with st.sidebar:
    st.markdown("### 📞 aliocallpro")
    st.caption(f"Session : **{st.session_state.user_role}**")
    st.divider()
    st.markdown("**Ligne VoIP Zadarma active :**")
    line_choice = st.selectbox(
        "Choisir le numéro sortant",
        [
            "+351 308 812 857 (Portugal Zadarma)",
            "+33 7 56 82 17 84 (France Zadarma)",
            "+351 920 093 373 (Mobile / WhatsApp)"
        ],
        label_visibility="collapsed"
    )
    st.session_state.active_line = line_choice.split(" (")[0]
    st.success(f"Actif : {st.session_state.active_line}")
    st.divider()
    menu = st.radio(
        "Navigation",
        [
            "📊 Tableau de Bord",
            "🧑‍💼 Recrutement PT (Konnecta / TP)",
            "🏨 Immobilier Gambie & Sénégal (8%)",
            "🤖 Équipe IA & Recrutement Agents",
            "📅 Calendrier Anti-Double Réservation",
            "☎️ Terminal VoIP & Canaux Sourcing"
        ]
    )
    st.divider()
    if st.button("🔒 Verrouiller la session", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.user_role = None
        st.rerun()

if menu == "📊 Tableau de Bord":
    st.title("📊 Tableau de Bord Global — Aliocallpro")
    c1, c2, c3, c4 = st.columns(4)
    total_comm = sum(i["commission"] for i in st.session_state.investors)
    c1.metric("Candidats Portugal", len(st.session_state.candidates))
    c2.metric("Investisseurs Gambie/Sénégal", len(st.session_state.investors))
    c3.metric("Commissions Potentielles (8%)", f"{total_comm:,.0f} €".replace(",", " "))
    c4.metric("Agents IA Actifs", len(st.session_state.agents))

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("🧑‍💼 Derniers Candidats (Konnecta / TP)")
        st.dataframe(pd.DataFrame(st.session_state.candidates)[["nom", "poste", "ville", "score", "statut"]], use_container_width=True)
    with col_b:
        st.subheader("🏨 Pipeline Immobilier & Hôtels (8%)")
        st.dataframe(pd.DataFrame(st.session_state.investors)[["nom", "pays_cible", "bien", "budget", "commission", "statut"]], use_container_width=True)

elif menu == "🧑‍💼 Recrutement PT (Konnecta / TP)":
    st.title("🧑‍💼 Pôle Recrutement & Sous-traitance Portugal")
    tab1, tab2, tab3 = st.tabs(["📋 Pipeline Candidats", "📄 Analyseur CV PDF & IA", "➕ Ajouter / Importer"])

    with tab1:
        statuts_rh = ["Nouveau CV", "Présélection IA", "Entretien", "Envoyé Konnecta / TP", "Recruté"]
        filtre = st.selectbox("Filtrer par étape", ["Tous"] + statuts_rh)
        for idx, cand in enumerate(st.session_state.candidates):
            if filtre != "Tous" and cand["statut"] != filtre:
                continue
            with st.expander(f"{cand['nom']} — {cand['poste']} | Score IA : {cand['score']}% [{cand['statut']}]", expanded=True):
                c1, c2, c3 = st.columns([2, 2, 1.5])
                with c1:
                    st.write(f"**Ville :** {cand['ville']}")
                    st.write(f"**Langues :** {cand['langues']}")
                    st.write(f"**Notes :** {cand['notes']}")
                with c2:
                    clean_phone = cand["telephone"].replace(" ", "").replace("+", "")
                    st.write(f"**Tél :** `{cand['telephone']}` | **E-mail :** `{cand['email']}`")
                    st.markdown(f"[📞 Appeler via Zadarma (sip:)](sip:{clean_phone}) • [💬 WhatsApp Direct](https://wa.me/{clean_phone}) • [✉️ E-mail](mailto:{cand['email']})")
                with c3:
                    new_st = st.selectbox("Changer statut", statuts_rh, index=statuts_rh.index(cand["statut"]) if cand["statut"] in statuts_rh else 0, key=f"st_c_{idx}")
                    if new_st != cand["statut"]:
                        st.session_state.candidates[idx]["statut"] = new_st
                        st.rerun()
                    if is_admin and st.button("🗑️ Supprimer", key=f"del_c_{idx}"):
                        st.session_state.candidates.pop(idx)
                        st.rerun()

    with tab2:
        st.subheader("📄 Analyse & Scoring Automatique de CV (PDF ou Texte)")
        offre_cible = st.text_input("Intitulé de l'offre partenaire", value="Conseiller Clientèle Francophone — Konnecta Portugal")
        mots_cles = st.text_input("Critères / Mots-clés recherchés (séparés par des virgules)", value="français, portugais, client, appel, télétravail, disponible, permis, vente")
        uploaded_pdf = st.file_uploader("Téléverser le CV du candidat (PDF)", type=["pdf"])
        cv_text_area = st.text_area("Ou coller le texte du CV / profil LinkedIn ici", height=160)

        extracted_text = cv_text_area
        if uploaded_pdf is not None:
            if HAS_PYPDF:
                reader = PdfReader(uploaded_pdf)
                pages_txt = []
                for page in reader.pages:
                    t = page.extract_text()
                    if t:
                        pages_txt.append(t)
                extracted_text = "\n".join(pages_txt)
                st.success(f"PDF lu avec succès ({len(reader.pages)} page(s)).")
            else:
                st.warning("Module pypdf non installé. Collez le texte du CV ci-dessus.")

        if st.button("⚡ Lancer l'analyse IA (Sofia RH)", type="primary"):
            sc, matched = score_cv_text(extracted_text, mots_cles)
            st.metric("Score d'adéquation avec l'offre", f"{sc} / 100 %")
            st.write("**Compétences / Critères détectés :**", ", ".join(matched) if matched else "Aucun mot-clé exact détecté")
            fiche_konnecta = (
                f"FICHE CANDIDAT PRÉSÉLECTIONNÉE — ALIOCALLPRO\n"
                f"Partenaire / Offre : {offre_cible}\n"
                f"Score IA : {sc}% | Critères validés : {', '.join(matched)}\n"
                f"Statut : Prêt pour entretien partenaire (Konnecta / TP)\n"
                f"Contact recruteur : Aliou Sané — {st.session_state.active_line} | contact@aliocallpro.com"
            )
            st.text_area("Fiche synthèse prête à envoyer au partenaire :", value=fiche_konnecta, height=140)

    with tab3:
        with st.form("add_cand_form"):
            st.subheader("Nouveau Candidat Portugal")
            nom_c = st.text_input("Nom complet *")
            tel_c = st.text_input("Téléphone (ex. +351 910 000 000) *")
            mail_c = st.text_input("E-mail")
            poste_c = st.selectbox("Offre / Partenaire", ["Konnecta — Francophone", "Teleperformance — Bilingue", "Autre mission Portugal"])
            ville_c = st.text_input("Ville / Région (ex. Castelo Branco, Porto, Télétravail)")
            lang_c = st.text_input("Langues & niveaux", value="Français (C1), Portugais (B1)")
            score_c = st.slider("Score initial (%)", 0, 100, 80)
            notes_c = st.text_area("Notes de qualification")
            if st.form_submit_button("Enregistrer le candidat"):
                if nom_c and tel_c:
                    st.session_state.candidates.append({
                        "id": f"CAND-{len(st.session_state.candidates)+1:03d}",
                        "nom": nom_c,
                        "telephone": tel_c,
                        "email": mail_c,
                        "poste": poste_c,
                        "ville": ville_c,
                        "langues": lang_c,
                        "score": score_c,
                        "statut": "Nouveau CV",
                        "notes": notes_c
                    })
                    st.success("Candidat ajouté au pipeline !")
                    st.rerun()

elif menu == "🏨 Immobilier Gambie & Sénégal (8%)":
    st.title("🏨 Pôle Immobilier, Hôtels & Terrains — Gambie & Sénégal (8%)")
    t1, t2, t3 = st.tabs(["💼 Pipeline Investisseurs", "📝 Générateur Teaser Confidentiel (Binta IA)", "➕ Nouvel Investisseur"])

    with t1:
        statuts_immo = ["Nouveau Lead", "Qualification Budget", "Visite / Visio", "Offre en cours", "Vendu (8% acquis)"]
        for idx, inv in enumerate(st.session_state.investors):
            with st.expander(f"{inv['nom']} ({inv['pays_cible']}) — {inv['bien']} | Commission 8% : {inv['commission']:,.0f} € [{inv['statut']}]", expanded=True):
                c1, c2, c3 = st.columns([2, 2, 1.5])
                with c1:
                    st.write(f"**Budget :** {inv['budget']:,.0f} € | **Commission Aliocallpro (8%) :** **{inv['commission']:,.0f} €**")
                    st.write(f"**Langue :** {inv['langue']} | **Notes :** {inv['notes']}")
                with c2:
                    clean_p = inv["telephone"].replace(" ", "").replace("+", "")
                    st.write(f"**Tél :** `{inv['telephone']}` | **E-mail :** `{inv['email']}`")
                    st.markdown(f"[📞 Appeler Zadarma](sip:{clean_p}) • [💬 WhatsApp](https://wa.me/{clean_p}) • [✉️ E-mail](mailto:{inv['email']})")
                with c3:
                    nst = st.selectbox("Étape", statuts_immo, index=statuts_immo.index(inv["statut"]) if inv["statut"] in statuts_immo else 0, key=f"st_i_{idx}")
                    if nst != inv["statut"]:
                        st.session_state.investors[idx]["statut"] = nst
                        st.rerun()
                    if is_admin and st.button("🗑️ Supprimer", key=f"del_i_{idx}"):
                        st.session_state.investors.pop(idx)
                        st.rerun()

    with t2:
        st.subheader("📝 Générateur de Teaser Confidentiel (Anglais / Français)")
        pays_b = st.selectbox("Pays du bien", ["Gambie (Kololi / Kotu / Bijilo / Banjul)", "Sénégal (Dakar / Saly / Somone / Cap Skirring)"])
        type_b = st.selectbox("Type d'actif", ["Hôtel / Complexe touristique", "Immeuble de rapport", "Terrain titré / Projet commercial"])
        prix_b = st.number_input("Prix de vente demandé (€)", min_value=50000, value=750000, step=25000)
        langue_t = st.radio("Langue du Teaser", ["Anglais (International / UK / Gambie)", "Français (Diaspora / Europe / Sénégal)"], horizontal=True)
        atouts_b = st.text_area("Points forts (sans divulguer l'adresse exacte)", value="Emplacement stratégique proche plage, fort taux d'occupation, titre foncier vérifié, rentabilité immédiate.")

        if st.button("✨ Générer le Teaser & Calculer la Commission 8%", type="primary"):
            comm_est = prix_b * 0.08
            st.success(f"Commission Aliocallpro estimée (8%) : {comm_est:,.2f} €")
            if "Anglais" in langue_t:
                teaser = (
                    f"CONFIDENTIAL INVESTMENT OPPORTUNITY — {pays_b.upper()}\n"
                    f"Asset Type: {type_b}\n"
                    f"Asking Price: €{prix_b:,.0f}\n"
                    f"Key Highlights: {atouts_b}\n"
                    f"Note: Exact location and financial audit shared upon buyer qualification and NDA.\n"
                    f"Contact: Aliou Sané — Aliocallpro International Real Estate | {st.session_state.active_line} | contact@aliocallpro.com"
                )
            else:
                teaser = (
                    f"OPPORTUNITÉ D'INVESTISSEMENT CONFIDENTIELLE — {pays_b.upper()}\n"
                    f"Type d'actif : {type_b}\n"
                    f"Prix de présentation : {prix_b:,.0f} €\n"
                    f"Atouts majeurs : {atouts_b}\n"
                    f"Note : L'adresse exacte et le dossier financier complet sont transmis après qualification de l'acquéreur.\n"
                    f"Contact : Aliou Sané — Aliocallpro International Real Estate | {st.session_state.active_line} | contact@aliocallpro.com"
                )
            st.text_area("Teaser prêt à diffuser (WhatsApp, LinkedIn, E-mail) :", value=teaser, height=180)

    with t3:
        with st.form("add_inv_form"):
            st.subheader("Ajouter un Investisseur / Acheteur")
            nom_i = st.text_input("Nom de l'investisseur *")
            tel_i = st.text_input("Téléphone / WhatsApp *")
            mail_i = st.text_input("E-mail")
            pays_i = st.selectbox("Destination", ["Gambie", "Sénégal"])
            bien_i = st.text_input("Bien ciblé (ex. Hôtel 30 chambres Kololi)")
            bud_i = st.number_input("Budget (€)", min_value=20000, value=500000, step=10000)
            lang_i = st.selectbox("Langue préférée", ["Anglais", "Français"])
            notes_i = st.text_area("Notes / Financement")
            if st.form_submit_button("Enregistrer l'investisseur"):
                if nom_i and tel_i:
                    st.session_state.investors.append({
                        "id": f"INV-{len(st.session_state.investors)+1:03d}",
                        "nom": nom_i,
                        "telephone": tel_i,
                        "email": mail_i,
                        "pays_cible": pays_i,
                        "bien": bien_i,
                        "budget": bud_i,
                        "commission": bud_i * 0.08,
                        "langue": lang_i,
                        "statut": "Nouveau Lead",
                        "notes": notes_i
                    })
                    st.success("Investisseur enregistré !")
                    st.rerun()

elif menu == "🤖 Équipe IA & Recrutement Agents":
    st.title("🤖 Studio Équipe IA — Recruter & Configurer vos Agents")
    c1, c2 = st.columns([1.4, 1])
    with c1:
        st.subheader("Vos Agents IA Actifs")
        for idx, ag in enumerate(st.session_state.agents):
            with st.container(border=True):
                st.markdown(f"### 🤖 {ag['nom']}")
                st.caption(f"Pôle : **{ag['pole']}** • Langues : **{ag['langues']}** • Autonomie : **{ag['autonomie']}**")
                st.write(ag["consignes"])
                if is_admin and len(st.session_state.agents) > 1:
                    if st.button("Retirer cet agent", key=f"del_ag_{idx}"):
                        st.session_state.agents.pop(idx)
                        st.rerun()
    with c2:
        st.subheader("➕ Recruter un Nouvel Agent IA")
        with st.form("recruit_agent_form"):
            ag_nom = st.text_input("Prénom & Titre de l'agent (ex. Fatou — Chasseuse Partenaires)")
            ag_pole = st.selectbox("Pôle d'affectation", ["Recrutement Portugal", "Immobilier Gambie & Sénégal", "Prospection Partenaires B2B", "Autre activité"])
            ag_lang = st.text_input("Langues maîtrisées", value="Français / Portugais / Anglais")
            ag_auto = st.selectbox("Niveau d'autonomie", ["Supervisé (Validation obligatoire)", "Équilibré", "Autonome"])
            ag_cons = st.text_area("Consignes métier & scripts de référence", height=120)
            if st.form_submit_button("Recruter cet Agent IA", type="primary"):
                if ag_nom and ag_cons:
                    st.session_state.agents.append({
                        "nom": ag_nom,
                        "pole": ag_pole,
                        "langues": ag_lang,
                        "autonomie": ag_auto,
                        "consignes": ag_cons
                    })
                    st.success(f"Agent {ag_nom} recruté avec succès !")
                    st.rerun()

elif menu == "📅 Calendrier Anti-Double Réservation":
    st.title("📅 Calendrier Partagé — Protection Anti-Double Réservation")
    col1, col2 = st.columns([1, 1.4])
    with col1:
        st.subheader("➕ Planifier un Créneau")
        with st.form("booking_form"):
            b_titre = st.text_input("Objet du rendez-vous * (ex. Entretien Konnecta / Visio Hôtel Gambie)")
            b_pole = st.selectbox("Pôle", ["Recrutement PT", "Immobilier Gambie & Sénégal", "Partenaires B2B"])
            b_date = st.date_input("Date", value=date.today())
            b_heure = st.time_input("Heure de début", value=time(14, 0))
            b_duree = st.selectbox("Durée (minutes)", [15, 30, 45, 60], index=1)
            b_contact = st.text_input("Téléphone / Contact")
            b_assigne = st.selectbox("Collaborateur assigné", ["Admin Aliou", "Recruteur 1", "Recruteur 2"])
            if st.form_submit_button("Vérifier & Réserver le créneau", type="primary"):
                d_str = str(b_date)
                h_str = b_heure.strftime("%H:%M")
                conflict, existing = check_double_booking(d_str, h_str, b_duree)
                if conflict:
                    st.error(f"⛔ DOUBLE RÉSERVATION BLOQUÉE : Un rendez-vous existe déjà sur ce créneau ({existing['titre']} à {existing['heure']} pendant {existing['duree']} min).")
                elif not b_titre:
                    st.warning("Veuillez saisir un objet pour le rendez-vous.")
                else:
                    st.session_state.bookings.append({
                        "id": f"RDV-{len(st.session_state.bookings)+1:03d}",
                        "titre": b_titre,
                        "pole": b_pole,
                        "date": d_str,
                        "heure": h_str,
                        "duree": b_duree,
                        "contact": b_contact,
                        "assigne": b_assigne
                    })
                    st.success("✅ Créneau réservé sans conflit !")
                    st.rerun()
    with col2:
        st.subheader("🗓️ Rendez-vous Confirmés")
        if st.session_state.bookings:
            df_b = pd.DataFrame(st.session_state.bookings)
            st.dataframe(df_b, use_container_width=True)
            if is_admin:
                del_id = st.selectbox("Annuler un rendez-vous (Admin)", [b["id"] for b in st.session_state.bookings])
                if st.button("Supprimer ce rendez-vous"):
                    st.session_state.bookings = [b for b in st.session_state.bookings if b["id"] != del_id]
                    st.rerun()

elif menu == "☎️ Terminal VoIP & Canaux Sourcing":
    st.title("☎️ Terminal VoIP Zadarma & Canaux de Sourcing")
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("📞 Appel Direct Zadarma & WhatsApp")
        st.info(f"Ligne sortante sélectionnée : **{st.session_state.active_line}**")
        num_dial = st.text_input("Numéro à appeler (avec indicatif pays)", value="+351 ")
        clean_dial = num_dial.replace(" ", "").replace("+", "")
        if clean_dial:
            st.markdown(f"### 👉 [Lancer appel Zadarma PC (sip:{clean_dial})](sip:{clean_dial})")
            st.markdown(f"### 👉 [Alternative Softphone (callto:{clean_dial})](callto:{clean_dial})")
            st.markdown(f"### 👉 [Ouvrir WhatsApp Direct](https://wa.me/{clean_dial})")
    with c2:
        st.subheader("🔍 Canaux Rapides de Recherche Prospects & Candidats")
        st.markdown("- **Recrutement Portugal (Candidats francophones) :** [Recherche LinkedIn PT Francophone](https://www.linkedin.com/search/results/people/?keywords=francophone%20portugal)")
        st.markdown("- **Portails Emploi Portugal :** [Net-Empregos](https://www.net-empregos.com/) • [Indeed Portugal](https://pt.indeed.com/)")
        st.markdown("- **Investisseurs Hôtels & Immo Gambie :** [LinkedIn Hospitality Africa](https://www.linkedin.com/search/results/people/?keywords=hotel%20investor%20gambia) • [Access Gambia Real Estate](https://www.accessgambia.com/)")
        st.markdown("- **Investisseurs & Diaspora Sénégal :** [Expat-Dakar Immobilier](https://www.expat-dakar.com/immobilier) • [LinkedIn Investissement Sénégal](https://www.linkedin.com/search/results/people/?keywords=investisseur%20immobilier%20dakar)")
