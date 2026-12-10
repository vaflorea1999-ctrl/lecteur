# lecteur

Agent analyste de document conversationnel, construit avec le [SDK Agents de Mistral](https://docs.mistral.ai/studio/agents/getting-started/quickstart).

Donnez-lui un lien vers un PDF ou un document Word (.docx) public, puis posez vos questions en langage naturel : il répond uniquement à partir du document, cite ses sources (page/passage), et dit explicitement quand une information ne figure pas dans le document — sans jamais extrapoler. La session conserve le document et tout l'historique : les questions de suivi ne demandent aucune réexplication.

## Fonctionnement

- `charger_document(url)` : outil qui télécharge le document et en extrait tout le texte (pypdf pour les PDF, python-docx pour les Word, avec repli OCR Mistral pour les PDF scannés sans couche de texte).
- Réponses en français, `temperature=0.2` pour des réponses factuelles stables.

## Déployer

```bash
git checkout main && git pull
mistral agents deploy
```

Le déploiement construit le `Dockerfile` du dépôt et met l'agent en ligne sous le nom `lecteur`. Prérequis : le connecteur GitHub connecté dans Mistral Studio (avec la GitHub App installée sur ce dépôt), et une clé `MISTRAL_API_KEY` dont l'utilisateur a un rôle d'accès Workflows (Developer ou Workspace Contributor).

## Interagir avec l'agent

1. **Vibe Code Web** : le lien imprimé par `mistral agents deploy` (« in Vibe Code Web ») ouvre une conversation avec l'agent déployé dans le navigateur.
2. **Terminal** : `mistral agents chat lecteur` — session durable hébergée par Mistral.
3. **Programme** : `agents.Agent.load_from(agent_name="lecteur")` puis `agent.run("...")`.

## Limites

- Formats : PDF et .docx (pas le format Word ancien .doc).
- Sessions déployées : le sandbox se libère après 4 h d'inactivité et la session se termine 24 h après son premier tour (défauts de la plateforme). Rouvrez alors une session et redonnez le lien.
- Texte extrait plafonné à 120 000 caractères (signalé par le champ `tronque`).
