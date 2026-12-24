import streamlit as st
import pandas as pd
from datetime import datetime, date, time, timedelta
from urllib.parse import quote

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

st.set_page_config(
    page_title="aliocallpro — Cockpit Central Multi-Pôles",
    page_icon="📞",
    layout="wide",
    initial_sidebar_state="expanded"
)

DEFAULT_CANDIDATES = [
    {"id": 1, "nom": "Kévin Moreau", "tel": "+33612345678", "email": "kevin.moreau@email.fr", "client": "Konnecta Portugal", "poste": "Conseiller Client FR/PT", "langues": "Français (Natif), Portugais (B2)", "statut": "Présélection IA", "score": 92, "notes": "Disponible immédiatement, expérience centre d'appel 2 ans."},
    {"id": 2, "nom": "Mariana Silva", "tel": "+351912345678", "email": "mariana.silva@email.pt", "client": "Teleperformance PT", "poste": "Support Technique FR", "langues": "Portugais (Natif), Français (C1)", "statut": "Envoyé Client", "score": 88, "notes": "Basée à Porto, télétravail possible."}
]

DEFAULT_INVESTORS = [
    {"id": 1, "nom": "David Thompson", "pays": "Gambie", "tel": "+447700900123", "email": "d.thompson@ukinvest.co.uk", "bien": "Hôtel 35 chambres — Kololi Beach", "budget": 850000, "statut": "Visite / Visio", "langue": "Anglais"},
    {"id": 2, "nom": "Cheikh Ndiaye", "pays": "Sénégal", "tel": "+221775554433", "email": "c.ndiaye@dakarimmo.sn", "bien": "Immeuble R+4 — Almadies Dakar", "budget": 620000, "statut": "Qualification Budget", "langue": "Français"}
]

DEFAULT_AGENTS = [
    {
        "id": 1,
        "nom": "Sofia",
        "pole": "Recrutement PT (Konnecta / TP)",
        "langues": "Portugais & Français",
        "autonomie": "Équilibré",
        "consignes": "Tu es Sofia, chargée de recrutement senior pour Aliocallpro Portugal (partenaire de Konnecta, Teleperformance et Concentrix). Ta mission est de présélectionner les candidats francophones et bilingues : 1) Français C1/C2 obligatoire, Portugais B1/B2 apprécié. 2) Résidence au Portugal ou déménagement immédiat confirmé (NIF / passeport UE). 3) Disponibilité immédiate et fibre optique pour le télétravail. 4) Générer la fiche synthèse (score > 75%) et bloquer un entretien de 15 min dans le calendrier anti-double réservation."
    },
    {
        "id": 2,
        "nom": "Binta",
        "pole": "Immobilier & Hôtels Gambie (8%)",
        "langues": "Anglais & Français",
        "autonomie": "Équilibré",
        "consignes": "Tu es Binta, conseillère en investissement immobilier et hôtelier pour Aliocallpro International (Gambie — commission 8 %). Ta mission est de qualifier les acheteurs internationaux (EN/FR) pour nos hôtels et terrains côtiers (Kololi, Kotu, Bijilo, Brufut, Banjul) : 1) Type d'actif recherché. 2) Budget disponible (min 250 000 €) et fonds propres. 3) Confidentialité stricte : ne jamais révéler le nom exact ni l'adresse d'un hôtel avant validation d'une visio avec Aliou Sané."
    },
    {
        "id": 3,
        "nom": "Amadou",
        "pole": "Immobilier & Terrains Sénégal (8%)",
        "langues": "Français & Anglais",
        "autonomie": "Équilibré",
        "consignes": "Tu es Amadou, conseiller en investissement immobilier et foncier pour Aliocallpro International (Sénégal — commission 8 %). Ta mission est d'accompagner les investisseurs privés et la diaspora sénégalaise pour les immeubles, hôtels et terrains titrés (Dakar, Almadies, Saly, Somone, Cap Skirring) : 1) Objectif locatif, hôtelier ou foncier. 2) Vérifier le budget et le financement. 3) Bloquer un rendez-vous visio avec Aliou Sané avant transmission des titres de propriété."
    }
]

DEFAULT_CANAUX = [
    {"id": 1, "categorie": "🇵🇹 Recrutement PT", "nom": "LinkedIn — Candidats Francophones Portugal", "url": "https://www.linkedin.com/search/results/people/?keywords=francais%20portugal%20service%20client"},
    {"id": 2, "categorie": "🇵🇹 Recrutement PT", "nom": "Indeed Portugal — Emplois Francophones", "url": "https://pt.indeed.com/jobs?q=franc%C3%AAs+call+center"},
    {"id": 3, "categorie": "🇬🇲 Immobilier Gambie", "nom": "LinkedIn — Investisseurs Hôtels Gambie", "url": "https://www.linkedin.com/search/results/people/?keywords=hotel%20investor%20gambia"},
    {"id": 4, "categorie": "🇸🇳 Immobilier Sénégal", "nom": "LinkedIn — Investisseurs Immobilier Dakar", "url": "https://www.linkedin.com/search/results/people/?keywords=investissement%20immobilier%20dakar"}
]

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.user_role = None
    st.session_state.user_name = ""

if "active_line" not in st.session_state:
    st.session_state.active_line = "+351 308 812 857"

if "candidats" not in st.session_state:
    st.session_state.candidats = [dict(x) for x in DEFAULT_CANDIDATES]

if "investisseurs" not in st.session_state:
    st.session_state.investisseurs = [dict(x) for x in DEFAULT_INVESTORS]

if "rdvs" not in st.session_state:
    st.session_state.rdvs = []

if "agents" not in st.session_state:
    st.session_state.agents = [dict(x) for x in DEFAULT_AGENTS]

if "canaux" not in st.session_state:
    st.session_state.canaux = [dict(x) for x in DEFAULT_CANAUX]

if not st.session_state.authenticated:
    st.markdown("<h1 style='text-align:center;'>📞 aliocallpro — Cockpit Central</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center;color:gray;'>Recrutement Portugal (Konnecta / TP) • Immobilier & Hôtels Gambie & Sénégal (8%) • VoIP Zadarma</p>", unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 1.4, 1])
    with col2:
        with st.container(border=True):
            st.subheader("🔐 Accès Sécurisé Équipe")
            st.success("🟢 Cockpit Opérationnel — Prêt pour l'équipe Aliocallpro")
            user_name = st.text_input("Votre prénom / poste (ex. Aliou, Recruteur 1)", value="Aliou")
            pin = st.text_input("Code PIN d'accès", type="password", placeholder="Entrez votre PIN")
            if st.button("Déverrouiller le Cockpit", type="primary", use_container_width=True):
                if pin == "1502":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "Admin Contrôle Total"
                    st.session_state.user_name = user_name or "Admin Aliou"
                    st.rerun()
                elif pin == "2026":
                    st.session_state.authenticated = True
                    st.session_state.user_role = "Recruteur / Collaborateur"
                    st.session_state.user_name = user_name or "Recruteur"
                    st.rerun()
                else:
                    st.error("Code PIN incorrect.")
    st.stop()

is_admin = (st.session_state.user_role == "Admin Contrôle Total")

with st.sidebar:
    st.markdown(f"### 👤 {st.session_state.user_name}")
    st.caption(f"Rôle : **{st.session_state.user_role}**")
    st.divider()
    menu = st.radio(
        "Navigation Cockpit",
        [
            "📊 Tableau de Bord Global",
            "🇵🇹 Recrutement PT (Konnecta / TP)",
            "🇬🇲🇸🇳 Immo & Hôtels (Gambie / Sénégal 8%)",
            "🤖 Studio Équipe Agents IA",
            "📅 Calendrier Anti-Double Réservation",
            "📞 Terminal VoIP & Canaux Sourcing"
        ]
    )
    st.divider()
    st.markdown("### 📞 Ligne Sortante Zadarma")
    line_choice = st.selectbox(
        "Choisir le numéro appelant :",
        [
            "🇵🇹 PT Zadarma (+351 308 812 857)",
            "🇫🇷 FR Zadarma (+33 7 56 82 17 84)",
            "📱 Mobile / WhatsApp (+351 920 093 373)"
        ]
    )
    if "308 812 857" in line_choice:
        st.session_state.active_line = "+351 308 812 857"
    elif "56 82 17 84" in line_choice:
        st.session_state.active_line = "+33 7 56 82 17 84"
    else:
        st.session_state.active_line = "+351 920 093 373"
    st.info(f"Ligne active : **{st.session_state.active_line}**")
    if st.button("🔒 Verrouiller la session", use_container_width=True):
        st.session_state.authenticated = False
        st.rerun()

candidats = st.session_state.candidats
investisseurs = st.session_state.investisseurs
rdvs = st.session_state.rdvs
agents = st.session_state.agents
canaux = st.session_state.canaux

def clean_phone(num):
    return "".join(c for c in str(num) if c.isdigit() or c == "+")

if menu == "📊 Tableau de Bord Global":
    st.title("📊 Cockpit Central Aliocallpro")
    st.caption(f"Opérateur : {st.session_state.user_name} • Ligne active : {st.session_state.active_line}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Candidats Portugal", len(candidats))
    c2.metric("Investisseurs Gambie/Sénégal", len(investisseurs))
    total_comm = sum(float(i.get("budget", 0)) * 0.08 for i in investisseurs)
    c3.metric("Commissions Potentielles (8%)", f"{total_comm:,.0f} €")
    c4.metric("Agents IA & Canaux Actifs", f"{len(agents)} IA / {len(canaux)} Canaux")
    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("🇵🇹 Derniers Candidats (Konnecta / TP)")
        if candidats:
            st.dataframe(pd.DataFrame(candidats)[["nom", "client", "poste", "statut", "score"]], use_container_width=True, hide_index=True)
        else:
            st.info("Aucun candidat enregistré.")
    with col_b:
        st.subheader("🇬🇲🇸🇳 Derniers Investisseurs (8%)")
        if investisseurs:
            df_inv = pd.DataFrame(investisseurs)
            df_inv["Commission 8% (€)"] = df_inv["budget"].astype(float) * 0.08
            st.dataframe(df_inv[["nom", "pays", "bien", "budget", "Commission 8% (€)", "statut"]], use_container_width=True, hide_index=True)
        else:
            st.info("Aucun investisseur enregistré.")

elif menu == "🇵🇹 Recrutement PT (Konnecta / TP)":
    st.title("🇵🇹 Recrutement Sous-Traitance Portugal")
    st.caption("Partenaires : Konnecta Portugal, Teleperformance, Webhelp / Concentrix")
    tab_kan, tab_cv, tab_add = st.tabs(["📋 Pipeline Kanban & Actions", "📄 Analyseur CV PDF (Sofia IA)", "➕ Ajouter un Candidat"])
    with tab_kan:
        etapes = ["Nouveau CV", "Présélection IA", "Entretien", "Envoyé Client", "Recruté"]
        cols = st.columns(len(etapes))
        for idx, etape in enumerate(etapes):
            with cols[idx]:
                st.markdown(f"#### {etape}")
                items = [c for c in candidats if c.get("statut") == etape]
                for c in items:
                    with st.container(border=True):
                        st.markdown(f"**{c.get('nom')}**")
                        st.caption(f"🏢 {c.get('client')} • 🎯 Score : **{c.get('score')}%**")
                        st.caption(f"🗣️ {c.get('langues')}")
                        tel_clean = clean_phone(c.get("tel", ""))
                        wa_num = tel_clean.replace("+", "")
                        msg_wa = quote(f"Bonjour {c.get('nom')}, suite à votre candidature pour {c.get('client')} au Portugal, êtes-vous disponible pour un échange rapide ?")
                        st.markdown(f"[📞 Zadarma](sip:{tel_clean}) • [💬 WhatsApp](https://wa.me/{wa_num}?text={msg_wa})")
                        new_statut = st.selectbox("Étape", etapes, index=idx, key=f"st_c_{c.get('id')}_{idx}", label_visibility="collapsed")
                        if new_statut != etape:
                            c["statut"] = new_statut
                            st.rerun()
                        if is_admin and st.button("🗑️", key=f"del_c_{c.get('id')}_{idx}"):
                            st.session_state.candidats = [x for x in candidats if x.get("id") != c.get("id")]
                            st.rerun()
    with tab_cv:
        st.subheader("📄 Lecteur & Scoring Automatique de CV PDF")
        col1, col2 = st.columns(2)
        with col1:
            offre_cible = st.selectbox("Offre Partenaire Cible", ["Konnecta Portugal — Conseiller Francophone", "Teleperformance — Support Client FR/PT", "Technicien Helpdesk Bilingue (Porto / Castelo Branco / Télétravail)"])
            mots_cles = st.text_input("Critères obligatoires (séparés par virgule)", value="français, portugais, client, télétravail, expérience, permis")
            uploaded_pdf = st.file_uploader("Téléverser le CV du candidat (PDF)", type=["pdf"])
            cv_text_manual = st.text_area("Ou coller le texte du CV / profil LinkedIn ici :", height=150)
        with col2:
            texte_analyse = cv_text_manual
            if uploaded_pdf is not None and PdfReader is not None:
                try:
                    reader = PdfReader(uploaded_pdf)
                    texte_analyse = "\n".join([page.extract_text() or "" for page in reader.pages])
                    st.success(f"PDF lu avec succès ({len(reader.pages)} page(s)).")
                except Exception as e:
                    st.error(f"Erreur lecture PDF : {e}")
            if st.button("⚡ Lancer l'Analyse IA (Sofia RH)", type="primary"):
                if not texte_analyse.strip():
                    st.warning("Veuillez téléverser un PDF ou coller le texte du CV.")
                else:
                    txt_low = texte_analyse.lower()
                    criteres = [m.strip().lower() for m in mots_cles.split(",") if m.strip()]
                    trouves = [m for m in criteres if m in txt_low]
                    manquants = [m for m in criteres if m not in txt_low]
                    score = min(98, max(45, int((len(trouves) / max(1, len(criteres))) * 100)))
                    st.metric("Score d'Adéquation Konnecta / TP", f"{score} %")
                    st.write(f"✅ **Critères détectés :** {', '.join(trouves) if trouves else 'Profil général'}")
                    st.write(f"⚠️ **À vérifier au téléphone :** {', '.join(manquants) if manquants else 'Tous les critères sont présents'}")
                    fiche = f"FICHE CANDIDAT — {offre_cible}\nScore IA : {score}%\nPoints forts : {', '.join(trouves)}\nPoints à valider : {', '.join(manquants)}\nTransmis par Aliou Sané — Aliocallpro PT"
                    st.text_area("Fiche synthèse prête à envoyer au partenaire :", value=fiche, height=130)
    with tab_add:
        with st.form("form_add_cand"):
            c1, c2 = st.columns(2)
            nom = c1.text_input("Nom & Prénom du candidat *")
            tel = c2.text_input("Téléphone (avec indicatif +351 / +33) *")
            email = c1.text_input("E-mail")
            client = c2.selectbox("Partenaire cible", ["Konnecta Portugal", "Teleperformance PT", "Concentrix / Webhelp", "Autre"])
            poste = c1.text_input("Intitulé du poste", value="Conseiller Client Francophone")
            langues = c2.text_input("Langues parlées", value="Français (C1), Portugais (B2)")
            score_init = st.slider("Score initial (%)", 50, 100, 80)
            notes = st.text_area("Notes de qualification")
            if st.form_submit_button("Enregistrer le candidat", type="primary"):
                if nom and tel:
                    new_id = max([x.get("id", 0) for x in candidats] + [0]) + 1
                    st.session_state.candidats.append({"id": new_id, "nom": nom, "tel": tel, "email": email, "client": client, "poste": poste, "langues": langues, "statut": "Nouveau CV", "score": score_init, "notes": notes})
                    st.success(f"Candidat {nom} enregistré !")
                    st.rerun()
                else:
                    st.error("Le nom et le téléphone sont obligatoires.")

elif menu == "🇬🇲🇸🇳 Immo & Hôtels (Gambie / Sénégal 8%)":
    st.title("🇬🇲🇸🇳 Immobilier, Hôtels & Terrains (Commission 8%)")
    st.caption("Zones prioritaires : Gambie (Kololi, Kotu, Bijilo, Brufut, Banjul) & Sénégal (Dakar, Saly, Somone, Cap Skirring)")
    tab_inv, tab_teaser, tab_new_inv = st.tabs(["💼 Pipeline Investisseurs (8%)", "📝 Générateur Teaser EN/FR (Binta & Amadou IA)", "➕ Nouvel Investisseur"])
    with tab_inv:
        for inv in investisseurs:
            comm = float(inv.get("budget", 0)) * 0.08
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([2, 2, 1.5, 1.5])
                with c1:
                    st.markdown(f"### {inv.get('nom')} ({inv.get('pays')})")
                    st.write(f"🏨 Bien ciblé : **{inv.get('bien')}**")
                with c2:
                    st.metric("Budget Investisseur", f"{float(inv.get('budget', 0)):,.0f} €")
                    st.success(f"💰 Commission 8% : **{comm:,.0f} €**")
                with c3:
                    st.write(f"🗣️ Langue : **{inv.get('langue')}**")
                    tel_clean = clean_phone(inv.get("tel", ""))
                    wa_num = tel_clean.replace("+", "")
                    st.markdown(f"[📞 Appeler Zadarma](sip:{tel_clean})")
                    st.markdown(f"[💬 WhatsApp Direct](https://wa.me/{wa_num})")
                with c4:
                    statuts_immo = ["Nouveau Lead", "Qualification Budget", "Visite / Visio", "Offre / Négociation", "Vendu (8%)"]
                    curr_idx = statuts_immo.index(inv.get("statut")) if inv.get("statut") in statuts_immo else 0
                    new_st = st.selectbox("Statut", statuts_immo, index=curr_idx, key=f"st_i_{inv.get('id')}")
                    if new_st != inv.get("statut"):
                        inv["statut"] = new_st
                        st.rerun()
                    if is_admin and st.button("🗑️ Supprimer", key=f"del_i_{inv.get('id')}"):
                        st.session_state.investisseurs = [x for x in investisseurs if x.get("id") != inv.get("id")]
                        st.rerun()
    with tab_teaser:
        st.subheader("📝 Générateur de Présentation Confidentielle (Anglais / Français)")
        c1, c2 = st.columns(2)
        with c1:
            pays_bien = st.selectbox("Pays", ["Gambie (Kololi / Kotu / Bijilo / Banjul)", "Sénégal (Dakar / Saly / Somone / Petite Côte)"])
            type_bien = st.text_input("Type de bien", value="Hôtel Boutique 30 chambres en activité proche plage")
            prix_bien = st.number_input("Prix de vente (€)", min_value=50000, value=950000, step=50000)
            lang_teaser = st.radio("Langue du Teaser", ["Anglais (Investisseurs Internationaux / UK)", "Français (Investisseurs Francophones / Diaspora)"])
        with c2:
            st.metric("Votre Commission Nette (8%)", f"{prix_bien * 0.08:,.0f} €")
            if "Anglais" in lang_teaser:
                teaser_txt = f"CONFIDENTIAL INVESTMENT OPPORTUNITY — {pays_bien.upper()}\nAsset: {type_bien}\nAsking Price: €{prix_bien:,.0f}\n- Prime coastal location with strong tourism occupancy.\n- Full dossier & exact location disclosed upon NDA.\nContact: Aliou Sané — Aliocallpro | WhatsApp: +351 920 093 373 | contact@aliocallpro.com"
            else:
                teaser_txt = f"OPPORTUNITÉ D'INVESTISSEMENT CONFIDENTIELLE — {pays_bien.upper()}\nActif : {type_bien}\nPrix de cession : {prix_bien:,.0f} €\n- Emplacement stratégique à fort rendement.\n- Dossier financier et adresse exacte après qualification.\nContact : Aliou Sané — Aliocallpro | WhatsApp : +351 920 093 373 | contact@aliocallpro.com"
            st.text_area("Teaser prêt à envoyer :", value=teaser_txt, height=200)
    with tab_new_inv:
        with st.form("form_add_inv"):
            c1, c2 = st.columns(2)
            nom_i = c1.text_input("Nom de l'investisseur / Fonds *")
            pays_i = c2.selectbox("Pays d'investissement", ["Gambie", "Sénégal"])
            tel_i = c1.text_input("Téléphone / WhatsApp *")
            email_i = c2.text_input("E-mail")
            bien_i = c1.text_input("Bien recherché (ex. Hôtel 40 ch., Terrain 2 ha)", value="Hôtel / Complexe touristique")
            budget_i = c2.number_input("Budget (€)", min_value=50000, value=500000, step=25000)
            lang_i = st.selectbox("Langue préférée", ["Anglais", "Français"])
            if st.form_submit_button("Enregistrer l'investisseur", type="primary"):
                if nom_i and tel_i:
                    new_id = max([x.get("id", 0) for x in investisseurs] + [0]) + 1
                    st.session_state.investisseurs.append({"id": new_id, "nom": nom_i, "pays": pays_i, "tel": tel_i, "email": email_i, "bien": bien_i, "budget": budget_i, "statut": "Nouveau Lead", "langue": lang_i})
                    st.success(f"Investisseur {nom_i} ajouté !")
                    st.rerun()

elif menu == "🤖 Studio Équipe Agents IA":
    st.title("🤖 Studio Équipe Agents IA")
    st.caption("Cliquez sur « Ouvrir le bureau » sous chaque agent pour modifier sa mission ou recrutez un nouvel assistant à droite.")
    col1, col2 = st.columns([1.4, 1])
    with col1:
        st.subheader("Vos Agents IA Actifs (Bureaux & Missions)")
        for ag in agents:
            with st.container(border=True):
                st.markdown(f"### 🤖 {ag.get('nom')} — *{ag.get('pole')}*")
                st.write(f"🗣️ **Langues :** {ag.get('langues')} • ⚙️ **Autonomie :** {ag.get('autonomie')}")
                st.info(ag.get("consignes"))
                with st.expander(f"📂 Ouvrir le bureau de {ag.get('nom')} (Modifier sa mission / consignes)"):
                    new_pole = st.text_input("Pôle / Spécialité", value=ag.get("pole", ""), key=f"ed_pole_{ag.get('id')}")
                    new_lang = st.text_input("Langues maîtrisées", value=ag.get("langues", ""), key=f"ed_lang_{ag.get('id')}")
                    auto_opts = ["Prudent", "Équilibré", "Proactif"]
                    curr_auto = auto_opts.index(ag.get("autonomie")) if ag.get("autonomie") in auto_opts else 1
                    new_auto = st.selectbox("Autonomie", auto_opts, index=curr_auto, key=f"ed_auto_{ag.get('id')}")
                    new_cons = st.text_area("Consignes et mission officielle", value=ag.get("consignes", ""), height=180, key=f"ed_cons_{ag.get('id')}")
                    c_save, c_del = st.columns([2, 1])
                    if c_save.button(f"💾 Enregistrer la mission de {ag.get('nom')}", key=f"save_ag_{ag.get('id')}", type="primary"):
                        ag["pole"] = new_pole
                        ag["langues"] = new_lang
                        ag["autonomie"] = new_auto
                        ag["consignes"] = new_cons
                        st.success(f"✅ Mission de {ag.get('nom')} mise à jour !")
                        st.rerun()
                    if is_admin and c_del.button("🗑️ Retirer", key=f"del_ag_{ag.get('id')}"):
                        st.session_state.agents = [x for x in agents if x.get("id") != ag.get("id")]
                        st.rerun()
    with col2:
        st.subheader("➕ Recruter un Nouvel Agent IA")
        with st.form("form_new_agent"):
            ag_nom = st.text_input("Prénom de l'Agent (ex. Claire, Marc, Fatou) *")
            ag_pole = st.text_input("Pôle / Spécialité *")
            ag_lang = st.text_input("Langues maîtrisées", value="Français & Portugais")
            ag_auto = st.selectbox("Niveau d'autonomie", ["Prudent", "Équilibré", "Proactif"])
            ag_cons = st.text_area("Consignes et scripts métier *", height=150)
            if st.form_submit_button("Recruter cet Agent IA", type="primary"):
                if ag_nom and ag_pole:
                    new_id = max([x.get("id", 0) for x in agents] + [0]) + 1
                    st.session_state.agents.append({"id": new_id, "nom": ag_nom, "pole": ag_pole, "langues": ag_lang, "autonomie": ag_auto, "consignes": ag_cons})
                    st.success(f"Agent {ag_nom} recruté !")
                    st.rerun()

elif menu == "📅 Calendrier Anti-Double Réservation":
    st.title("📅 Agenda Partagé Anti-Double Réservation")
    st.caption("Bloque automatiquement tout conflit horaire entre vos collaborateurs.")
    c1, c2 = st.columns([1, 1.4])
    with c1:
        st.subheader("➕ Réserver un Créneau")
        with st.form("form_rdv"):
            titre_rdv = st.text_input("Objet (ex. Entretien Konnecta — Kévin) *")
            pole_rdv = st.selectbox("Pôle", ["Recrutement PT", "Immobilier Gambie/Sénégal", "Partenaires B2B"])
            date_rdv = st.date_input("Date", value=date.today())
            heure_rdv = st.time_input("Heure de début", value=time(10, 0))
            duree_rdv = st.selectbox("Durée (minutes)", [15, 30, 45, 60], index=1)
            if st.form_submit_button("Vérifier & Bloquer le Créneau", type="primary"):
                if not titre_rdv:
                    st.error("Veuillez indiquer l'objet du rendez-vous.")
                else:
                    new_start = datetime.combine(date_rdv, heure_rdv)
                    new_end = new_start + timedelta(minutes=duree_rdv)
                    conflit = False
                    for r in rdvs:
                        if str(r.get("date_rdv")) == str(date_rdv):
                            try:
                                h_parts = str(r.get("heure_rdv")).split(":")
                                ex_start = datetime.combine(date_rdv, time(int(h_parts[0]), int(h_parts[1])))
                                ex_end = ex_start + timedelta(minutes=int(r.get("duree", 30)))
                                if new_start < ex_end and new_end > ex_start:
                                    conflit = True
                                    st.error(f"⛔ CONFLIT HORAIRE DÉTECTÉ : Le créneau chevauche '{r.get('titre')}' ({r.get('heure_rdv')}). Double réservation bloquée !")
                                    break
                            except Exception:
                                pass
                    if not conflit:
                        new_id = max([x.get("id", 0) for x in rdvs] + [0]) + 1
                        st.session_state.rdvs.append({"id": new_id, "titre": titre_rdv, "pole": pole_rdv, "date_rdv": str(date_rdv), "heure_rdv": heure_rdv.strftime("%H:%M"), "duree": duree_rdv, "operateur": st.session_state.user_name})
                        st.success("✅ Créneau confirmé et verrouillé pour toute l'équipe !")
                        st.rerun()
    with c2:
        st.subheader("🗓️ Créneaux Réservés")
        if not rdvs:
            st.info("Aucun rendez-vous planifié pour le moment.")
        else:
            for r in rdvs:
                with st.container(border=True):
                    ca, cb = st.columns([4, 1])
                    ca.markdown(f"**{r.get('date_rdv')} à {r.get('heure_rdv')}** ({r.get('duree')} min) — **{r.get('titre')}**")
                    ca.caption(f"Pôle : {r.get('pole')} • Réservé par : {r.get('operateur')}")
                    if is_admin and cb.button("🗑️", key=f"del_r_{r.get('id')}"):
                        st.session_state.rdvs = [x for x in rdvs if x.get("id") != r.get("id")]
                        st.rerun()

elif menu == "📞 Terminal VoIP & Canaux Sourcing":
    st.title("📞 Terminal VoIP Multi-Lignes & Canaux d'Acquisition")
    c1, c2 = st.columns([1, 1.3])
    with c1:
        st.subheader("☎️ Appel Direct Zadarma & WhatsApp")
        st.info(f"Ligne sélectionnée : **{st.session_state.active_line}**")
        num_dial = st.text_input("Numéro à appeler (avec indicatif pays)", value="+351")
        msg_direct = st.text_area("Message WhatsApp / E-mail rapide", value="Bonjour, je suis Aliou Sané d'Aliocallpro. Avez-vous 5 minutes pour échanger ?")
        num_clean = clean_phone(num_dial)
        wa_clean = num_clean.replace("+", "")
        st.markdown(f"### [📞 Lancer Appel Zadarma (sip:)](sip:{num_clean})")
        st.markdown(f"### [💬 Ouvrir WhatsApp Direct](https://wa.me/{wa_clean}?text={quote(msg_direct)})")
    with c2:
        st.subheader("🔎 Canaux d'Acquisition & Sourcing Actifs")
        for cn in canaux:
            with st.container(border=True):
                ca, cb = st.columns([4, 1])
                ca.markdown(f"**{cn.get('categorie')}** — [{cn.get('nom')}]({cn.get('url')})")
                if is_admin and cb.button("🗑️", key=f"del_cn_{cn.get('id')}"):
                    st.session_state.canaux = [x for x in canaux if x.get("id") != cn.get("id")]
                    st.rerun()
        with st.expander("➕ Ajouter un nouveau canal / groupe Facebook / portail"):
            with st.form("form_add_canal"):
                cn_cat = st.selectbox("Pôle concerné", ["🇵🇹 Recrutement PT", "🇬🇲 Immobilier Gambie", "🇸🇳 Immobilier Sénégal", "🤝 Partenaires B2B"])
                cn_nom = st.text_input("Nom du canal (ex. Groupe FB Expats Portugal)")
                cn_url = st.text_input("Lien URL complet (https://...)")
                if st.form_submit_button("Activer ce canal", type="primary"):
                    if cn_nom and cn_url.startswith("http"):
                        new_id = max([x.get("id", 0) for x in canaux] + [0]) + 1
                        st.session_state.canaux.append({"id": new_id, "categorie": cn_cat, "nom": cn_nom, "url": cn_url})
                        st.success(f"Canal '{cn_nom}' ajouté !")
                        st.rerun()
                    else:
                        st.error("Veuillez saisir un nom et une URL valide commençant par http.")
