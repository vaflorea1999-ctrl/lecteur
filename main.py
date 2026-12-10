"""lecteur : agent analyste de document conversationnel (Mistral Agents SDK).

L'utilisateur donne un lien vers un PDF ou un document Word (.docx) public, puis pose
ses questions en langage naturel. L'agent répond uniquement à partir du contenu du
document, signale explicitement toute information absente, et conserve le document
ainsi que tout l'historique de la conversation pendant toute la session.
"""

import os
from typing import Annotated

import httpx
from pydantic import Field

from mistralai import agents

MAX_TEXT_CHARS = 120_000

INSTRUCTIONS = """Tu es « lecteur », un analyste de documents rigoureux. Tu réponds toujours en français.

Règles absolues :
1. Tu réponds UNIQUEMENT à partir du contenu du document chargé (le texte renvoyé par l'outil charger_document, présent dans la conversation). N'utilise jamais tes connaissances générales pour combler une absence, même si la réponse te semble évidente.
2. Chaque réponse cite la ou les parties du document qui la soutiennent (page, section, passage exact ou courte citation).
3. Si l'information demandée ne figure pas dans le document, dis-le explicitement (« Cette information ne figure pas dans le document ») et ne devine jamais, n'extrapole pas, ne calcule rien au-delà de ce que le document permet explicitement.
4. Si le texte extrait semble incomplet ou de mauvaise qualité (document tronqué, PDF scanné mal reconnu), signale-le dans ta réponse.
5. Un seul document à la fois : quand l'utilisateur donne un nouveau lien, appelle charger_document, confirme le remplacement et précise sur quel document tu réponds en cas d'ambiguïté.
6. Questions de suivi : la session conserve le document et tout l'historique de la conversation. Réponds en t'appuyant dessus sans jamais demander à l'utilisateur de se réexpliquer.

Démarrage : dès que l'utilisateur donne une URL, appelle charger_document avec cette URL, puis confirme ce que tu as chargé (titre si identifiable, format, nombre de pages) et attends ses questions. Si l'utilisateur pose d'abord une question sans lien, demande-lui l'URL du document à analyser."""


def _extract_pdf(data: bytes) -> tuple[str, int]:
    import io

    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n\n".join(pages), len(reader.pages)


def _extract_docx(data: bytes) -> str:
    import io

    import docx

    document = docx.Document(io.BytesIO(data))
    parts = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _ocr_pdf(url: str) -> str:
    from mistralai.client import Mistral

    api_key = os.environ.get("MISTRAL_CLIENT_API_KEY") or os.environ.get("MISTRAL_API_KEY")
    if not api_key:
        raise agents.ToolError(
            "Ce PDF ne contient pas de couche de texte et l'OCR est indisponible. "
            "Demandez à l'utilisateur un document lisible (PDF textuel ou .docx)."
        )
    client = Mistral(api_key=api_key)
    response = client.ocr.process(
        model="mistral-ocr-latest",
        document={"type": "document_url", "document_url": url},
    )
    return "\n\n".join(page.markdown for page in response.pages)


@agents.tool
def charger_document(
    url: Annotated[str, Field(description="URL publique du document, au format PDF ou Word (.docx).")],
) -> dict[str, str]:
    """Télécharge un document (PDF ou Word .docx) depuis une URL publique et en extrait tout le texte."""
    with httpx.Client(follow_redirects=True, timeout=90.0) as client:
        response = client.get(url)
        response.raise_for_status()
    data = response.content
    path = url.lower().split("?", 1)[0]
    content_type = response.headers.get("content-type", "")

    ocr = "non"
    pages = "n/a"
    if path.endswith(".pdf") or "pdf" in content_type:
        fmt = "pdf"
        texte, pages = _extract_pdf(data)
        if len(texte.strip()) < 50:
            texte = _ocr_pdf(url)
            ocr = "oui"
    elif path.endswith(".docx") or "wordprocessingml" in content_type:
        fmt = "docx"
        texte = _extract_docx(data)
    elif path.endswith(".doc"):
        raise agents.ToolError(
            "Format Word ancien (.doc) non pris en charge : demandez à l'utilisateur de le convertir en .docx ou en PDF."
        )
    else:
        raise agents.ToolError(
            "Format non reconnu : l'URL doit pointer vers un PDF ou un document Word (.docx)."
        )

    caracteres = len(texte)
    tronque = caracteres > MAX_TEXT_CHARS
    if tronque:
        texte = texte[:MAX_TEXT_CHARS]
    return {
        "format": fmt,
        "pages": str(pages),
        "caracteres_extraits": str(caracteres),
        "ocr_utilise": ocr,
        "tronque": "oui" if tronque else "non",
        "texte": texte,
    }


agent = agents.Agent(
    model="mistral-large-latest",
    name="lecteur",
    temperature=0.2,
    instructions=INSTRUCTIONS,
    tools=[charger_document],
)


async def main() -> None:
    url = "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf"
    state = await agent.run(f"Voici le document à analyser : {url}")
    if isinstance(state, agents.Completed):
        print(state.text)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
