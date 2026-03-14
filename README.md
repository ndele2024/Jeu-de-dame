# Jeu de Dames IA

Application complete avec un backend FastAPI et un frontend Angular pour simuler et rejouer une partie de dames entre agents IA.

## Backend

- Architecture separee en `models`, `services`, `controllers`
- API REST pour lister les agents, creer une partie et suivre son avancement
- 6 agents disponibles : `naive`, `aggressive`, `defensive`, `promotion`, `mobility`, `minimax`
- Statistiques en temps reel : tours, captures, pieces restantes, temps moyen de decision, duree totale

Demarrage :

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Frontend

- Selection des deux agents
- Choix du temps par tour entre 1 et 5 secondes
- Barre de progression pendant la generation
- Relecture avec `play`, `pause`, `avancer`, `reculer`, `stop`, `replay` et vitesse variable
- Affichage du vainqueur et des statistiques

Demarrage :

```bash
cd frontend
npm install
npx ng serve
```

Le frontend appelle l'API sur `http://localhost:8000`.