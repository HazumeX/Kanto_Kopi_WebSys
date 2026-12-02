# Kanto Coffee Web System (`Kanto_Kopi_WebSys`)

An upgraded Django café ordering, Counter POS, inventory, staff scheduling, and analytics web system preserving the original **Kanto Coffee** obsidian (`#161616`), warm beige (`#e3ded5`), sage (`#81b29a`), amber (`#e09f3e`), and terracotta (`#e07a5f`) design language.

## Quick Start

```powershell
python manage.py migrate
python manage.py seed_kanto
python manage.py runserver
```

- **Customer Menu:** `http://127.0.0.1:8000/`
- **Staff & Admin Portal:** `http://127.0.0.1:8000/login/`

### Demo Accounts (created by `seed_kanto`)
| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `admin123` |
| Employee (Head Barista) | `justine` | `staff123` |
| Employee (Cashier) | `eduardo` | `staff123` |

## Opening in Visual Studio / VS Code
- **Visual Studio:** Open `Kanto_Kopi_WebSys.sln` and press **F5**.
- **VS Code:** Open the `Kanto_Kopi_WebSys` folder and press **F5** (or run the pre-configured tasks in `.vscode/tasks.json`).
