"""Autonomous Conversation Learning helpers (v1.0 2026-12-29, v1.1 fixes).

Real product, data-first: one eligibility decision shared by registry and
retrieval, meaning treated as a hypothesis until the block evidences the
intended sense, reception only from a verified response, curiosity that
dispatches in a later cycle within budget, and dashboard counters derived
only from persisted state. No counter here promotes a claim;
production_use stays False everywhere. Simulated observations are kept
separate from real evidence in every counter.
"""
import hashlib, json, re, unicodedata, zlib
from collections import Counter
from datetime import date, datetime, timezone, timedelta
from policy import (norm, family_key, blind_reserved, rights_decision_ok,
                    country_id, contains_expression)

SOURCE_STATUSES = ("READY", "VERIFY_LICENSE", "WAITING_PERMISSION",
                   "PAYMENT_REQUIRED", "TEMPORARILY_BLOCKED", "RESTRICTED",
                   "BLIND_RESERVED")
CATEGORIES = ("local_radio", "podcast", "public_interview", "oral_history",
              "open_corpus", "community_media", "university_repository",
              "authorized_social", "open_audiovisual")
PLACEHOLDERS = {"", "unknown", "none", "null", "n/a", "not_recorded",
                "not-recorded", "unverified", "pending"}
CITY_COUNTRY = {"Cuenca": "EC", "Mendoza": "AR"}
ALLOWED_RESTRICTIONS = {"noncommercial_aggregate_research_only",
    "noncommercial_sharealike_aggregate_research_only", "formal_edited",
    "no_raw_transcript_storage", "no_production_use", "attribution_required"}
NON_NATURAL_MODES = ("quotation", "advertising", "teaching", "fiction",
                     "name", "explanation")

def known(value):
    return value is not None and norm(str(value)) not in PLACEHOLDERS

def _fold(s):
    return "".join(c for c in unicodedata.normalize(
        "NFD", norm(s).replace("-", " ").replace("_", " "))
        if unicodedata.category(c) != "Mn")

def _slug(v):
    return _fold(str(v or "")).replace(" ", "-")

def stable_key(source):
    """One stable key for registry lookup, retry and history, independent
    of mutable metadata (rights text, flags) that changes between cycles."""
    if isinstance(source, dict) and source.get("id"):
        return str(source["id"])
    if isinstance(source, dict):
        basis = "|".join(str(source.get(k) or "") for k in
                         ("source", "creator_family", "url", "city"))
    else:
        basis = str(source or "")
    return "src-" + hashlib.sha256(norm(basis).encode()).hexdigest()[:16]

def fingerprint(source, status):
    """Deterministic across Python processes (never builtin hash())."""
    d = (source or {}).get("rights_decision") or {}
    payload = {
        "status": status,
        "url": (source or {}).get("url"),
        "city": (source or {}).get("city"),
        "country": (source or {}).get("country"),
        "family": family_key((source or {}).get("creator_family", ""),
                             (source or {}).get("url", "")),
        "enabled": (source or {}).get("enabled") is True,
        "geography_status": (source or {}).get("geography_status"),
        "origin_checked": (source or {}).get("origin_checked") is True,
        "item_date": (source or {}).get("item_date"),
        "flags": {k: bool((source or {}).get(k)) for k in (
            "restricted", "waiting_permission", "requires_payment",
            "payment_required", "synthetic", "ai_generated", "ai_output",
            "blind_reserved", "holdout", "withdrawn", "simulated")},
        "format": (source or {}).get("format"),
        "asset_paths": (source or {}).get("asset_paths"),
        "origin_type": (source or {}).get("origin_type"),
        "rights": {k: d.get(k) for k in (
            "status", "revoked", "transcript_inspection",
            "participants_cleared", "public_aggregate_metadata",
            "aggregate_research_use", "review_on", "expires_on",
            "restrictions", "audio_transcription", "recurring_feed")},
    }
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def _truthy(v):
    return v is True or v == 1 or _slug(v) in ("true", "yes")

def blocking_reason(source, today=None):
    """Explicit protective blockers, checked before any network use.
    Conflicting metadata resolves protectively: a cleared/enabled source
    that is also restricted, unpaid, waiting, withdrawn, expired, blind
    or synthetic is blocked, whatever the positive fields say.
    Returns (status, reason) or None."""
    if not isinstance(source, dict):
        return "RESTRICTED", "source_not_a_record"
    today = today or date.today()
    d = source.get("rights_decision") if isinstance(
        source.get("rights_decision"), dict) else {}
    fam = family_key(source.get("creator_family", ""), source.get("url", ""))
    # Canonical university blind reservations win over everything else.
    if _truthy(source.get("blind_reserved")) or _truthy(source.get("holdout")) \
            or blind_reserved(fam):
        if _truthy(source.get("blind_reserved")) or _truthy(source.get("holdout")):
            return "BLIND_RESERVED", "holdout_or_synthetic"
        return "BLIND_RESERVED", "blind_family_reserved"
    status_fields = {_slug(source.get(k)) for k in
                     ("status", "rights_status", "permission_status",
                      "access_status", "payment_status")}
    decision_status = _slug(d.get("status") or d.get("decision"))
    if _truthy(source.get("withdrawn")) or _truthy(source.get("permission_withdrawn")) \
            or d.get("revoked") is True or _truthy(d.get("withdrawn")) \
            or status_fields & {"withdrawn", "revoked", "permission-withdrawn"} \
            or decision_status in ("withdrawn", "revoked"):
        return "RESTRICTED", "rights_withdrawn"
    expiry_raw = d.get("expires_on") or d.get("review_on") or source.get("expires_on")
    try:
        expiry = date.fromisoformat(str(expiry_raw)) if expiry_raw else None
    except ValueError:
        expiry = None
    if (expiry and expiry < today) or status_fields & {"expired"} \
            or decision_status == "expired":
        return "RESTRICTED", "rights_decision_expired"
    if _truthy(source.get("restricted")) \
            or status_fields & {"restricted", "blocked", "denied"} \
            or decision_status in ("restricted", "denied", "rejected") \
            or _slug(source.get("rights")) == "restricted":
        return "RESTRICTED", "restricted"
    if any(_truthy(source.get(k)) for k in
           ("synthetic", "ai_generated", "ai_output")) \
            or _slug(source.get("origin_type")) in (
                "ai-output", "ai-generated", "synthetic", "synthetic-speech"):
        return "RESTRICTED", "holdout_or_synthetic"
    if any(_truthy(source.get(k)) for k in
           ("requires_payment", "payment_required", "paywall",
            "requires_subscription", "unpaid")) \
            or status_fields & {"payment-required", "unpaid",
                                "paywall", "subscription-required"}:
        return "PAYMENT_REQUIRED", "payment_required"
    if any(_truthy(source.get(k)) for k in
           ("waiting_permission", "awaiting_permission",
            "permission_pending")) \
            or status_fields & {"waiting-permission", "awaiting-permission",
                                "permission-pending", "pending-permission"}:
        return "WAITING_PERMISSION", "waiting_permission"
    return None

def _url_shape_ok(url):
    m = re.fullmatch(r"https://([a-z0-9.-]+\.[a-z]{2,})(/[A-Za-z0-9_./-]*)?",
                     str(url or ""))
    return bool(m) and ".." not in str(url)

def eligibility(source, retry_after="", now=None, allow_simulated=False,
                today=None):
    """The single eligibility decision for registry and retrieval.
    Eligible only when every gate passes; anything restricted, unpaid,
    waiting, withdrawn, expired, blind, synthetic or unverified is
    ineligible and must make zero requests, including robots checks."""
    def no(status, reason):
        return dict(eligible=False, status=status, reason=reason,
                    production_use=False)
    if not isinstance(source, dict) or not source.get("id"):
        return no("VERIFY_LICENSE", "source_missing_id")
    blocked = blocking_reason(source, today=today)
    if blocked:
        return no(*blocked)
    if _truthy(source.get("simulated")) and not allow_simulated:
        return no("RESTRICTED", "simulated_not_enabled_in_real_config")
    if source.get("enabled") is not True:
        return no("VERIFY_LICENSE", "not_enabled_ready_for_review")
    if source.get("city") not in CITY_COUNTRY:
        return no("VERIFY_LICENSE", "city_out_of_pilot_scope")
    if country_id(source.get("country")) != CITY_COUNTRY[source["city"]]:
        return no("VERIFY_LICENSE", "ambiguous_geography_country_mismatch")
    if source.get("geography_status") != "unambiguous" \
            or not source.get("city_evidence_ref"):
        return no("VERIFY_LICENSE", "ambiguous_geography_unverified")
    if source.get("origin_type") != "human_conversation":
        return no("VERIFY_LICENSE", "not_human_conversation")
    if not source.get("creator_family") or not source.get("origin_id"):
        return no("VERIFY_LICENSE", "missing_family_or_origin")
    if source.get("origin_checked") is not True:
        return no("VERIFY_LICENSE", "origin_unchecked")
    try:
        item_date = date.fromisoformat(str(source.get("item_date")))
    except ValueError:
        return no("VERIFY_LICENSE", "item_date_unverified")
    if item_date > (today or date.today()):
        return no("VERIFY_LICENSE", "item_date_future")
    d = source.get("rights_decision")
    if not isinstance(d, dict):
        return no("VERIFY_LICENSE", "rights_decision_missing")
    if d.get("transcript_inspection") is not True:
        return no("VERIFY_LICENSE", "transcript_inspection_not_cleared")
    if d.get("participants_cleared") is not True:
        return no("WAITING_PERMISSION", "participants_not_cleared")
    if d.get("public_aggregate_metadata") is not True:
        return no("VERIFY_LICENSE", "aggregate_metadata_not_cleared")
    extra = set(d.get("restrictions") or []) - ALLOWED_RESTRICTIONS
    if extra:
        return no("RESTRICTED",
                  "restriction_not_supported:" + ",".join(sorted(extra)))
    if not _url_shape_ok(source.get("url", "")):
        return no("VERIFY_LICENSE", "url_not_pre_reviewed_https")
    ok, why = rights_decision_ok(source)
    if not ok:
        status = "RESTRICTED" if "expired" in why or "revoked" in why \
            else "VERIFY_LICENSE"
        return no(status, why)
    if retry_after:
        now = now or datetime.now(timezone.utc)
        try:
            until = datetime.fromisoformat(str(retry_after).replace("Z", "+00:00"))
            if until.tzinfo is None:
                until = until.replace(tzinfo=timezone.utc)
        except ValueError:
            return no("TEMPORARILY_BLOCKED", "cooldown_unparseable_fail_closed")
        if until > now:
            return no("TEMPORARILY_BLOCKED", "cooldown")
    return dict(eligible=True, status="READY",
                reason="cleared_for_research_inspection",
                production_use=False)

def classify_status(source, retry_after=""):
    """Canonical registry status: the same eligibility decision retrieval
    uses, so registry and fetcher can never disagree."""
    if not isinstance(source, dict):
        return "RESTRICTED"
    # Registry opportunities (no retrieval shape yet) keep their declared
    # queue meaning unless an explicit blocker says otherwise.
    blocked = blocking_reason(source)
    if blocked:
        return blocked[0]
    if source.get("category") in CATEGORIES and not source.get("url") \
            and source.get("enabled") is not True:
        if source.get("permission_basis") == "creator_authorization" \
                and (source.get("rights_decision") or {}).get(
                    "participants_cleared") is not True:
            return "WAITING_PERMISSION"
        return "VERIFY_LICENSE"
    return eligibility(source, retry_after=retry_after,
                       allow_simulated=_truthy(source.get("simulated")))["status"]

def registry_update(state, sources, run, now=None):
    """Persist every discovered source + status. Unchanged blocked
    sources are not re-investigated until their next_check date is due;
    a changed fingerprint or a due date re-opens investigation."""
    now = now or datetime.now(timezone.utc)
    reg = state.setdefault("conversation_registry", {})
    retry = state.get("listening_retry", {})
    counts = Counter()
    for s in sources or []:
        if not isinstance(s, dict):
            continue
        sid = stable_key(s)
        retry_after = retry.get(sid, "")
        status = classify_status(s, retry_after)
        fp = fingerprint(s, status)
        prev = reg.get(sid, {})
        due = True
        if prev.get("next_check"):
            try:
                due = datetime.fromisoformat(
                    str(prev["next_check"]).replace("Z", "+00:00")) <= now
            except ValueError:
                due = True
        if prev.get("fingerprint") == fp and status != "READY" and not due:
            counts[status] += 1
            continue  # unchanged and not due: preserve, do not re-investigate
        if status in ("VERIFY_LICENSE", "WAITING_PERMISSION", "PAYMENT_REQUIRED"):
            next_check = (now + timedelta(days=30)).isoformat()
        elif status == "TEMPORARILY_BLOCKED" and retry_after:
            next_check = retry_after
        else:
            next_check = None
        reg[sid] = dict(status=status, category=s.get("category", "unknown"),
                        city=s.get("city"), family=family_key(
                            s.get("creator_family", ""), s.get("url", "")),
                        fingerprint=fp, last_checked_run=run,
                        next_check=next_check,
                        simulated=bool(s.get("simulated")),
                        production_use=False)
        counts[status] += 1
    return dict(counts)

# --- Reception: a response is not a wording judgment ---
# Liking a word, refusing a favor and objecting to wording are different
# events. Reception is inferred only from a verified response by the
# relevant participant; anything else stays unknown.
_WORDING = ("esa palabra", "esa expresion", "ese termino", "ese modo de hablar",
            "como me hablas", "como me habla", "tu forma de hablar",
            "su forma de hablar", "ese lenguaje", "hablarme asi",
            "hablar asi", "tratarme de vos", "tutearme")
_OBJECTION = ("trate de usted", "tratame de usted", "no me hables asi",
              "no me hable asi", "no digas eso", "no diga eso",
              "me incomoda", "me incomodo", "me ofende", "me molesta",
              "no me gusta", "prefiero que no", "mejor no digas",
              "no uses esa", "no use esa", "deja de decir", "deje de decir")
_POSITIVE_WORDING = ("me encanta", "me gusta", "que linda", "que buena",
                     "me fascina", "adoro", "hermosa")
_DECLINE = ("hoy no puedo", "no puedo", "no tengo tiempo", "otro dia",
            "no me da el tiempo", "estoy ocupado", "estoy ocupada",
            "no llego", "me es imposible")
_WELCOME = ("claro", "con gusto", "dale", "por supuesto", "que necesitas",
            "encantado", "encantada", "gracias", "jaja", "buenisimo",
            "perfecto", "de una")

def _negated_before(text, phrase):
    """True when a negation directly governs the cue ('no me incomoda')."""
    idx = text.find(phrase)
    if idx < 0:
        return False
    before = text[max(0, idx - 24):idx]
    return bool(re.search(r"\b(no|nunca|jamas|tampoco|ni)\s+(\w+\s+){0,2}$",
                          before.strip() + " "))

def reception(next_block, response_verified=True, speaker_id=None,
              previous_speaker_id=None):
    """Structured reception from the following conversational block.

    response_verified must be established by the caller (the next block
    is a response from a different, relevant participant). Unverified or
    same-speaker continuation text yields unknown, never a judgment."""
    base = dict(response_occurred=False, response_type="unknown",
                about_wording="unknown", reason_known=False,
                appropriateness="unknown",
                response_verified=bool(response_verified),
                speaker_id=speaker_id,
                previous_speaker_id=previous_speaker_id)
    text = _fold(next_block or "")
    if len(text) < 3:
        return base
    if not response_verified:
        base["uncertainty"] = ["next_block_not_verified_response"]
        return base
    if speaker_id and previous_speaker_id and speaker_id == previous_speaker_id:
        base["response_verified"] = False
        base["uncertainty"] = ["same_speaker_continuation_not_response"]
        return base
    base["response_occurred"] = True
    about_wording = any(c in text for c in _WORDING)
    objection = [c for c in _OBJECTION if c in text
                 and not _negated_before(text, c)]
    # 'trate de usted' / 'no me hables asi' are wording objections by form;
    # softer cues (me incomoda, no me gusta) need a wording target, else
    # the cause is unclear and stays unknown.
    strong = [c for c in objection if c in (
        "trate de usted", "tratame de usted", "no me hables asi",
        "no me hable asi", "no digas eso", "no diga eso",
        "no uses esa", "no use esa", "deja de decir", "deje de decir",
        "prefiero que no")]
    if strong or (objection and about_wording):
        return dict(base, response_type="objection_to_wording",
                    about_wording=True, reason_known=True,
                    appropriateness="objection_recorded_for_this_recipient")
    if about_wording and any(c in text for c in _POSITIVE_WORDING) \
            and not any(_negated_before(text, c) for c in _POSITIVE_WORDING
                        if c in text):
        # Liking a word is not permission and not appropriateness evidence.
        return dict(base, response_type="positive_about_wording",
                    about_wording=True, reason_known=True,
                    appropriateness="unknown")
    if any(c in text for c in _DECLINE):
        return dict(base, response_type="declined_favor",
                    about_wording="unknown", reason_known=False,
                    appropriateness="unknown")
    if objection:
        # Negative feeling, target/cause unclear: preserve uncertainty.
        return dict(base, response_type="negative_response_cause_unclear",
                    about_wording="unknown", reason_known=False,
                    appropriateness="unknown")
    welcome = [c for c in _WELCOME if c in text
               and not _negated_before(text, c)
               and not (c == "claro" and "claro que no" in text)]
    if welcome:
        return dict(base, response_type="welcomed",
                    about_wording="unknown", reason_known=False,
                    appropriateness="evidenced_for_this_context_only")
    return dict(base, response_type="other_response",
                about_wording="unknown", reason_known=False,
                appropriateness="unknown")

_SPEAKER_RE = re.compile(
    r"^\s*(?:[-—–]\s*)?([A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.'-]{0,30}"
    r"(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ.'-]{0,30}){0,2})\s*:\s+")

def speaker_of(block):
    """(speaker_id_hash, text_without_label). Labels are hashed, never
    stored raw. Unlabelled blocks have no verified speaker."""
    m = _SPEAKER_RE.match(block or "")
    if not m:
        return None, block or ""
    label = norm(m.group(1))
    if label in ("http", "https", "nota", "fuente"):
        return None, block or ""
    return hashlib.sha256(label.encode()).hexdigest()[:12], \
        (block or "")[m.end():]

# --- Speech mode + meaning-as-hypothesis ---
SPEECH_CUES = {
    "quotation": ("dijo que", "dice que", "cuenta que", "conto que",
                  "segun", "relato que", "afirmo que", "aseguro que",
                  "cito", "entre comillas", "en palabras de"),
    "teaching": ("significa", "quiere decir", "se dice", "palabra",
                 "vocabulario", "diccionario", "modismo", "jerga",
                 "expresion local", "termino local", "en la lista"),
    "advertising": ("compra ahora", "compra ya", "comprá ahora",
                    "aprovecha", "aprovechá", "oferta", "promocion",
                    "envio gratis", "pedi ya", "llama ya", "visitanos",
                    "cuotas sin interes", "stock limitado", "precio final"),
    "fiction": ("personaje", "novela", "cuento", "capitulo", "narrador",
                "protagonista", "ficcion", "en la historia"),
    "explanation": ("es decir", "explico", "o sea que significa"),
}
_NAME_PREFIX = ("don", "dona", "senor", "senora", "familia", "apellido",
                "se llama", "llamado", "llamada")

def speech_mode(block, context, expression=None):
    if context == "counter_evidence":
        return "counterevidence"
    raw = block or ""
    t = _fold(raw)
    if expression:
        # Proper-name use: capitalised mid-sentence, or after a name cue.
        for m in re.finditer(re.escape(expression), raw, re.I):
            before = raw[:m.start()].rstrip()
            token = m.group(0)
            if token[:1].isupper() and before and \
                    before[-1] not in ".!?¡¿\n":
                return "name"
            if any(_fold(before).endswith(c) for c in _NAME_PREFIX):
                return "name"
    for mode in ("teaching", "quotation", "advertising", "fiction",
                 "explanation"):
        if any(_fold(c) in t for c in SPEECH_CUES[mode]):
            return mode
    if context == "mention_or_list":
        return "explanation"
    return "spontaneous_use_candidate"

_DEGREE_GLOSS = ("huge", "impressive", "excessive", "enormous", "tremendous",
                 "intensifier", "very big", "massive", "incredible amount")
_MAGNITUDE_CUES = ("enorme", "tremendo", "gigante", "muchisimo", "cantidad",
                   "monton", "barbaridad", "inmenso", "colosal", "bestial")
_STOP_AFTER = {"de", "y", "que", "en", "a", "con", "por", "para", "es",
               "esta", "fue", "era", "muy", "tan", "mas", "del", "al"}
_COPULA = {"es", "esta", "fue", "era", "parece", "quedo", "anda", "sigue"}

def meaning_evidence(block, record, mode):
    """(status, basis): supported | ambiguous | other_sense | non_natural.
    A dictionary sense is a hypothesis; the block itself must evidence
    the intended sense. No discriminating evidence -> ambiguous, never
    a forced match. Generic patterns only, no per-expression examples."""
    if mode in NON_NATURAL_MODES:
        return "non_natural", "speech_mode_" + mode
    record = record or {}
    expr = _fold(record.get("expression") or "")
    text = _fold(block or "")
    tokens = re.findall(r"[a-z0-9]+", text)
    if not expr or expr not in tokens:
        return "ambiguous", "expression_not_located"
    # Record-supplied discriminating cues, when a reviewer provides them.
    for cue in record.get("alternate_sense_cues") or []:
        if _fold(cue) in text:
            return "other_sense", "alternate_sense_cue"
    for cue in record.get("sense_cues") or []:
        if _fold(cue) in text:
            return "supported", "record_sense_cue"
    gloss = _fold(record.get("sense") or "")
    idx = tokens.index(expr)
    prev_tok = tokens[idx - 1] if idx else ""
    next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else ""
    if any(g in gloss for g in _DEGREE_GLOSS):
        # Degree/intensifier sense: prenominal position before a noun is
        # the discriminating pattern; predicative or postposed adjective
        # position is the literal-property reading, not the intensifier.
        determiners = ("un", "una", "unos", "unas", "el", "la", "los",
                       "las", "este", "esta", "ese", "esa", "que", "tan",
                       "muy", "otro", "otra")
        if (prev_tok in determiners or idx == 0) \
                and next_tok and next_tok not in _STOP_AFTER:
            return "supported", "prenominal_degree_position"
        if any(c in text for c in _MAGNITUDE_CUES):
            return "supported", "magnitude_cotext"
        if prev_tok:
            # Predicative, postposed or adverbial position is the
            # literal-property reading, not the intensifier.
            return "other_sense", "predicative_or_postposed_literal_position"
        return "ambiguous", "degree_sense_not_discriminated"
    if "joke" in gloss or "kidding" in gloss or "exclamation" in gloss:
        if re.search(r"[!¡]\s*" + re.escape(expr) + r"\b", text) or \
                re.search(r"\b" + re.escape(expr) + r"\s*[!]", text) or \
                "jaja" in text:
            return "supported", "exclamative_use"
        return "ambiguous", "joke_sense_not_discriminated"
    # No generic discriminator for this gloss type yet: preserve the
    # ambiguity instead of assuming the dictionary sense.
    return "ambiguous", "no_discriminating_evidence_for_sense"

def dimensions(source, record, block, next_block, context,
               reception_verified=False, speaker_id=None,
               next_speaker_id=None):
    mode = speech_mode(block, context, (record or {}).get("expression"))
    m_status, m_basis = meaning_evidence(block, record, mode)
    rec = reception(next_block, response_verified=reception_verified,
                    speaker_id=next_speaker_id,
                    previous_speaker_id=speaker_id)
    unknown = [k for k in ("relationship", "audience", "intent", "tone")
               if not known((record or {}).get(k)) and not known(source.get(k))]
    if m_status != "supported":
        unknown.append("meaning")
    return dict(
        expression=(record or {}).get("expression"),
        # Hypothesis is labelled as such; meaning is asserted only when
        # the block evidences the intended sense.
        intended_sense_hypothesis=(record or {}).get("sense") or "unknown",
        meaning=((record or {}).get("sense") if m_status == "supported"
                 else "unknown"),
        meaning_status=m_status, meaning_basis=m_basis,
        location=dict(city=source.get("city"), country=source.get("country"),
                      scope="city" if source.get("geography_status") == "unambiguous" else "unknown"),
        register=source.get("register", "unknown"),
        relationship=source.get("relationship", "unknown"),
        audience=source.get("audience", "unknown"),
        intent=source.get("intent", "unknown"), tone=source.get("tone", "unknown"),
        reception=rec, date=source.get("item_date"),
        provenance=dict(source_id=source.get("id"),
                        family=family_key(source.get("creator_family", ""), source.get("url", "")),
                        url=source.get("url")),
        uncertainty=unknown + ([] if rec["reason_known"] else ["reception_reason"]),
        speech_mode_detail=mode)

# --- Curiosity: findings -> persisted queue -> later-cycle dispatch ---
MAX_CURIOSITY_PER_CYCLE = 4

def curiosity_enqueue(state, findings, run):
    q = state.setdefault("research_queue", [])
    seen = {(norm(x.get("city")), norm(x.get("expression")), x.get("action"))
            for x in q if x.get("status") == "queued"}
    added = 0
    for f in findings or []:
        action = f.get("action")
        if not action:
            continue
        k = (norm(f.get("city")), norm(f.get("expression")), action)
        if k in seen:
            continue
        seen.add(k); added += 1
        q.append(dict(city=f.get("city"), expression=f.get("expression"),
                      action=action, reason=f.get("reason", action),
                      queued_run=run, status="queued", attempts=0,
                      responses=0, results=0, production_use=False))
    return added

def _adapter_outcome(raw):
    """Normalise a search adapter return into attempts / successful
    responses / result counts, tracked separately.
    int  -> searches attempted (0 = skipped, not executed); legacy hits
            mirror the int so older callers keep their recorded count.
    dict -> {attempted, responses|successful_responses, results|hits,
             cooldown_until, reason}
    None/False -> skipped without dispatch."""
    if isinstance(raw, dict):
        attempted = int(raw.get("attempted", raw.get("attempts", 0)) or 0)
        responses = int(raw.get("responses",
                                raw.get("successful_responses", 0)) or 0)
        results = int(raw.get("results", raw.get("hits", 0)) or 0)
        return attempted, responses, results, raw.get("cooldown_until"), \
            raw.get("reason")
    if raw is None or raw is False:
        return 0, 0, 0, None, "skipped_no_dispatch"
    attempted = int(raw or 0)
    if attempted <= 0:
        return 0, 0, 0, None, "skipped_no_dispatch"
    return attempted, 1, attempted, None, None

def curiosity_execute(state, run, search_fn, max_tasks=MAX_CURIOSITY_PER_CYCLE,
                      quota=None, now=None):
    """Dispatch queued follow-ups from earlier cycles only.

    A finding queued in cycle N dispatches in N+1 or later, at most four
    queued tasks per cycle and inside any provider quota passed in.
    Deferred work stays pending. A skipped request (zero attempted, or
    cooldown) never counts as executed. Provider failure stays queued
    with a cooldown and can recover in a later cycle. A genuine
    zero-result response is executed with results=0."""
    now = now or datetime.now(timezone.utc)
    budget = max(0, min(int(max_tasks), MAX_CURIOSITY_PER_CYCLE))
    if quota is not None:
        budget = min(budget, max(0, int(quota)))
    executed, examined = [], 0
    for item in state.get("research_queue", []):
        if examined >= budget:
            break
        if item.get("status") != "queued":
            continue
        if item.get("queued_run") is not None \
                and item.get("queued_run") == run:
            continue  # same cycle as the finding: defer, do not dispatch
        cooldown = item.get("cooldown_until")
        if cooldown:
            try:
                until = datetime.fromisoformat(
                    str(cooldown).replace("Z", "+00:00"))
                if until.tzinfo is None:
                    until = until.replace(tzinfo=timezone.utc)
            except ValueError:
                until = None
            if until and until > now:
                item["last_skip_reason"] = "cooldown"
                continue  # not an attempt, not executed, stays pending
            item.pop("cooldown_until", None)
        examined += 1
        try:
            raw = search_fn(item["city"], item["expression"], item["action"])
        except Exception as exc:
            item["attempts"] = int(item.get("attempts", 0)) + 1
            item["failures"] = int(item.get("failures", 0)) + 1
            item.update(status="queued", last_error=type(exc).__name__,
                        last_attempt_run=run,
                        cooldown_until=(now + timedelta(hours=6)).isoformat())
            continue
        attempted, responses, results, cooldown_until, reason = \
            _adapter_outcome(raw)
        if attempted <= 0:
            item["skips"] = int(item.get("skips", 0)) + 1
            item["last_skip_reason"] = reason or "skipped_no_dispatch"
            item["last_skip_run"] = run
            if cooldown_until:
                item["cooldown_until"] = cooldown_until
            continue  # skipped: pending, never executed
        item["attempts"] = int(item.get("attempts", 0)) + attempted
        item["responses"] = int(item.get("responses", 0)) + responses
        item["results"] = int(item.get("results", 0)) + results
        item.update(status="executed", executed_run=run,
                    hits=item["results"], last_attempt_run=run)
        item.pop("cooldown_until", None)
        executed.append(dict(city=item["city"], expression=item["expression"],
                             action=item["action"], run=run,
                             attempts=attempted, responses=responses,
                             results=results, hits=results,
                             production_use=False))
    if executed:
        state.setdefault("executed_searches", []).extend(executed)
    return executed

def findings_from(observations, decisions):
    out = []
    for d in decisions or []:
        if d.get("simulated"):
            continue  # simulated outcomes never dispatch real searches
        out.append(dict(city=d.get("city"), expression=d.get("expression"),
                        action=d.get("action"), reason="assess_decision"))
    for o in observations or []:
        if o.get("simulated"):
            continue
        if o.get("context") == "counter_evidence":
            out.append(dict(city=o.get("city"), expression=o.get("expression"),
                            action="resolve_conflict", reason="contradiction"))
        elif o.get("context") == "ambiguous_sense":
            out.append(dict(city=o.get("city"), expression=o.get("expression"),
                            action="investigate_meaning",
                            reason="meaning_not_evidenced"))
    return out

# --- Assessment trace: prior judgment -> change -> next search ---
def record_assessment(state, result, run, observations=None):
    """Persist one trace entry per decision: prior judgment, evidence
    locators, what changed, what stayed uncertain, next search, and
    whether this is a repeat of the prior result. Simulated evidence
    is traced separately and never merged into real counts."""
    history = state.setdefault("assessment_history", [])
    entries = []
    for d in (result or {}).get("decisions", []):
        city, expr = d.get("city"), d.get("expression")
        obs = [o for o in observations or []
               if norm(o.get("city")) == norm(city)
               and norm(o.get("expression")) == norm(expr)]
        simulated = bool(obs) and all(o.get("simulated") for o in obs)
        prior = next((h for h in reversed(history)
                      if norm(h.get("city")) == norm(city)
                      and norm(h.get("expression")) == norm(expr)
                      and bool(h.get("simulated")) == simulated), None)
        locators = sorted({o.get("locator") for o in obs if o.get("locator")})
        uncertain = sorted({u for o in obs
                            for u in (o.get("dimensions") or {}).get(
                                "uncertainty", [])})
        if any((o.get("dimensions") or {}).get("meaning_status")
               not in (None, "supported") for o in obs):
            uncertain = sorted(set(uncertain) | {"meaning"})
        current = dict(action=d.get("action"),
                       candidates=int(d.get("candidates", 0) or 0),
                       conflicts=int(d.get("conflicts", 0) or 0),
                       inspected=int(d.get("inspected", 0) or 0))
        repeat = bool(prior) and prior.get("judgment") == current \
            and prior.get("evidence_locators") == locators
        if prior is None:
            changed = "first_assessment"
        elif repeat:
            changed = "repeat_no_change"
        else:
            changed = "judgment_or_evidence_changed"
        entry = dict(run=run, city=city, expression=expr,
                     prior_judgment=(prior or {}).get("judgment"),
                     judgment=current, evidence_locators=locators,
                     what_changed=changed, stayed_uncertain=uncertain,
                     next_search=d.get("action"), repeat_result=repeat,
                     simulated=simulated, production_use=False)
        history.append(entry)
        entries.append(entry)
    state["assessment_history"] = history[-500:]
    return entries

# --- PDF text (stdlib, fail-closed) ---
def pdf_text(raw):
    if not raw.startswith(b"%PDF"):
        raise ValueError("not_pdf")
    pages = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", raw, re.S):
        data = m.group(1)
        try:
            data = zlib.decompress(data)
        except Exception:
            pass
        texts = re.findall(rb"\((?:\\.|[^()\\])*\)\s*Tj", data)
        texts += [t for grp in re.findall(rb"\[(.*?)\]\s*TJ", data, re.S)
                  for t in re.findall(rb"\((?:\\.|[^()\\])*\)", grp)]
        if texts:
            texts = [re.sub(rb"^\(|\).*?$", b"", t) for t in texts]
            page = b" ".join(texts).decode("latin-1", "ignore")
            page = page.replace("\\(", "(").replace("\\)", ")")
            if page.strip():
                pages.append(page)
    if not pages:
        raise ValueError("pdf_no_extractable_text")
    return "\n\n".join(f"[p.{i+1}] {p}" for i, p in enumerate(pages))

def cue_span_seconds(text):
    """Actual processed span from timed cues (max cue end), or None."""
    ends = []
    for m in re.finditer(
            r"(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}\s*-->\s*"
            r"((?:\d{1,2}:)?\d{2}:\d{2})[.,]\d{3}", text or ""):
        parts = [int(p) for p in m.group(1).split(":")]
        ends.append(parts[-1] + 60 * parts[-2] +
                    (3600 * parts[-3] if len(parts) == 3 else 0))
    return float(max(ends)) if ends else None

# --- Dashboard counters from persisted state only ---
def dashboard_counters(state, records=None):
    """Private-pipeline counters. Known vocabulary is separated from
    newly discovered expressions, audio duration is counted once per
    processed clip, production counts come from the actual gate, and
    unavailable data is reported explicitly instead of as a fake zero
    (the numeric field stays 0 for shape compatibility, with the
    data_availability entry saying it is unavailable). Simulated
    observations never enter the real counters."""
    reg = state.get("conversation_registry", {})
    obs = state.get("observations", [])
    conv = [o for o in obs if o.get("source_id") and not o.get("simulated")]
    simulated = [o for o in obs if o.get("source_id") and o.get("simulated")]
    hist = state.get("conversation_history", {})
    statuses = Counter(v.get("status") for v in reg.values()
                       if isinstance(v, dict) and not v.get("simulated"))
    availability = {}

    known_keys = None
    if records is not None:
        known_keys = {(norm((r.get("place") or {}).get("city")),
                       norm(r.get("expression"))) for r in records}
    observed_keys = {(norm(o.get("city")), norm(o.get("expression")))
                     for o in conv}
    # Expressions discovered outside the known vocabulary, when a
    # discovery surface has recorded them as such.
    discovered = {(norm(d.get("city")), norm(d.get("expression")))
                  for d in state.get("discovered_expressions", [])
                  if isinstance(d, dict) and not d.get("simulated")}
    if known_keys is None:
        known_observed = 0
        new_discovered = 0
        availability["new_expressions_discovered"] = \
            "unavailable_no_vocabulary_records_supplied"
        availability["known_expressions_observed"] = \
            "unavailable_no_vocabulary_records_supplied"
    else:
        known_observed = len(observed_keys & known_keys)
        new_discovered = len((observed_keys | discovered) - known_keys)

    # Audio: once per clip from inspection history; legacy per-observation
    # seconds are deduplicated by clip identity, never summed per hit.
    clips, unavailable_clips = {}, 0
    for key, v in hist.items():
        if not isinstance(v, dict) or v.get("duplicate") or v.get("simulated"):
            continue
        if v.get("audio_seconds_processed") is not None:
            clips[v.get("clip_id") or key] = float(
                v["audio_seconds_processed"])
        elif v.get("audio_duration_basis") == "unavailable":
            unavailable_clips += 1
    for o in conv:
        if o.get("audio_seconds") is not None:
            clip = o.get("clip_id") or o.get("item_id") or o.get("url")
            clips[clip] = max(clips.get(clip, 0.0), float(o["audio_seconds"]))
    audio_minutes = round(sum(clips.values()) / 60, 2)
    if unavailable_clips:
        availability["audio_minutes_processed"] = \
            f"partial_{unavailable_clips}_clip_duration_unavailable"

    # Corroboration: supported natural use only. Quotation, advertising,
    # teaching, fiction, names and ambiguous sense never corroborate.
    fams = {}
    for o in conv:
        dims = o.get("dimensions") or {}
        if o.get("context") != "possible_natural_use_needs_review":
            continue
        if dims.get("speech_mode_detail") in NON_NATURAL_MODES:
            continue
        if dims.get("meaning_status") not in (None, "supported"):
            continue
        fams.setdefault((norm(o.get("city")), norm(o.get("expression"))),
                        set()).add(o.get("family"))

    if records is None:
        production_ready = 0
        availability["production_ready_claims"] = \
            "unavailable_no_vocabulary_records_supplied"
    else:
        production_ready = sum(
            1 for r in records if r.get("usable_in_production") is True)
    executed = state.get("executed_searches", [])
    return dict(
        surface="private_pipeline",
        sources_discovered=len([v for v in reg.values()
                                if isinstance(v, dict)
                                and not v.get("simulated")]),
        sources_by_status={s: statuses.get(s, 0) for s in SOURCE_STATUSES},
        sources_immediately_accessible=statuses.get("READY", 0),
        sources_awaiting_permission=statuses.get("WAITING_PERMISSION", 0),
        conversations_inspected=sum(
            1 for v in hist.values()
            if isinstance(v, dict) and not v.get("duplicate")
            and not v.get("blocked") and not v.get("simulated")),
        audio_minutes_processed=audio_minutes,
        audio_clips_processed=len(clips),
        audio_duration_unavailable_clips=unavailable_clips,
        linguistic_observations=len(conv),
        known_expressions_observed=known_observed,
        new_expressions_discovered=new_discovered,
        ambiguous_sense_observations=sum(
            1 for o in conv if o.get("context") == "ambiguous_sense"),
        non_natural_observations=sum(
            1 for o in conv
            if (o.get("dimensions") or {}).get("speech_mode_detail")
            in NON_NATURAL_MODES),
        independent_corroborations=sum(1 for v in fams.values()
                                       if len(v) >= 2),
        contradictions=sum(1 for o in conv
                           if o.get("context") == "counter_evidence"),
        knowledge_changes=sum(
            1 for v in state.get("knowledge_history", [])
            if not (isinstance(v, dict) and v.get("simulated"))),
        production_ready_claims=production_ready,
        failed_sources={k: v for k, v in statuses.items() if k != "READY"},
        next_research_actions=[dict(city=q.get("city"),
                                    expression=q.get("expression"),
                                    action=q.get("action"))
                               for q in state.get("research_queue", [])
                               if q.get("status") == "queued"],
        executed_searches=len(executed),
        search_attempts=sum(int(e.get("attempts", 0) or 0) for e in executed),
        search_responses=sum(int(e.get("responses", 0) or 0)
                             for e in executed),
        search_results=sum(int(e.get("results", e.get("hits", 0)) or 0)
                           for e in executed),
        simulated_observations=len(simulated),
        simulated_conversations_inspected=sum(
            1 for v in hist.values()
            if isinstance(v, dict) and not v.get("duplicate")
            and v.get("simulated")),
        data_availability=availability,
        production_use=False)
