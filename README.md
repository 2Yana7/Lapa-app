# Lapa

Lapa is a web app for managing pet profiles, tracking weight and care, planning meals, and analyzing pet food. The interface is currently in Russian.

![Lapa's food analysis screen showing the result, recognized data, and missing information](docs/images/food-analysis.jpg)

## What you can do

- Keep separate profiles for cats and dogs, with weight history and care notes.
- Plan meals, calculate portions from the food's calorie density, and add feeding reminders to the care journal.
- Add a food from a product URL or enter the label by hand, then review the extracted information.
- Run a general food analysis or check how the food fits a specific pet. The report explains which checks passed, flags restrictions, and lists missing data.

## How food analysis works

1. **Import.** Django extracts the text from a product page. If a language model is configured, it can turn that text into structured fields. Pydantic validates the response, and the app opens an editable draft. A rule-based parser provides a fallback.
2. **Classify.** Character-level TF-IDF and logistic regression in scikit-learn assign ingredients to categories such as animal protein, fat, and fiber. Explicit rules cover known ingredient names.
3. **Evaluate.** The rules engine checks ingredients and declared nutrients against the selected pet's profile. The report explains the result and identifies gaps in the source data.

The backend uses **Django REST Framework** with SQLite for local development and optional PostgreSQL. The frontend uses **TypeScript, React Native and Expo Router**.

## Run locally

Requires Python 3.13 and Node.js with npm. From the project root in PowerShell, run:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py train_ingredient_model
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

In a second terminal:

```powershell
Set-Location client
npm ci
Copy-Item .env.example .env
npm run web
```

Open [localhost:8081](http://localhost:8081) and sign in with the username and password created above. The sample configuration uses SQLite. For local sign-up, set `LEGAL_DEMO_MODE=true` in the server's `.env`. With SMTP unset, verification codes appear in the backend console. For LLM-assisted import, add a provider key to the server's `.env`.

## More about the project

- [Ingredient classifier and its limitations](docs/ml-model.md)
- [Food analysis rules and sources](docs/evidence-based-food-analysis.md)
- [How the compatibility score is calculated](docs/recommendation-scoring.md)
