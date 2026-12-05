<div align="center">



\# 🎱 SNOOKER CLUB MANAGEMENT SYSTEM



\### A BETTER WAY TO RUN THE CLUB.



A Django-based management system for handling the everyday operations of a snooker club — from live games and automated billing to customer records and business reporting.



<br>



\[!\[Python](https://img.shields.io/badge/Python-3.14-3776AB?style=flat-square\&logo=python\&logoColor=white)](https://www.python.org/)

\[!\[Django](https://img.shields.io/badge/Django-5.2-092E20?style=flat-square\&logo=django\&logoColor=white)](https://www.djangoproject.com/)

\[!\[Database](https://img.shields.io/badge/Database-SQLite-003B57?style=flat-square\&logo=sqlite\&logoColor=white)](https://www.sqlite.org/)

\[!\[Tests](https://img.shields.io/badge/Tests-157%20Passed-238636?style=flat-square)](#testing)



<br>



\*\*GAME MANAGEMENT\*\* \&nbsp;·\&nbsp; \*\*BILLING\*\* \&nbsp;·\&nbsp; \*\*CUSTOMERS\*\* \&nbsp;·\&nbsp; \*\*REPORTING\*\*



<br>



</div>



\---



\## Overview



A snooker club is more than a collection of tables. Running one involves managing sessions, calculating game charges, recording payments, maintaining customer information and keeping track of business activity.



The \*\*Snooker Club Management System\*\* brings these operations together in one web application.



Built with Python and Django, it provides separate workspaces for administrators and staff, structured game management, billing workflows and reporting tools.



The focus was to build a practical application around the way a club operates — not simply a collection of disconnected CRUD pages.



\## At a glance



| Area | Capabilities |

|:--|:--|

| Game management | Regular, private, hourly and century sessions |

| Billing | Automatic bill generation, pending bills and payments |

| Pricing | Administrator-controlled game rates |

| Customers | Customer records and management |

| Sales | Sales history, discounts and transaction records |

| Reports | Table-wise reports and combined PDF reporting |

| Access control | Separate Admin and Staff roles and permissions |



\## How the system works



<div align="center">



\*\*01 — START A GAME\*\*



Select a table and manage the game session.



<br>↓<br>



\*\*02 — CALCULATE THE CHARGES\*\*



Apply the configured game rates and calculate the amount due.



<br>↓<br>



\*\*03 — GENERATE THE BILL\*\*



Completed games automatically create bills.



<br>↓<br>



\*\*04 — RECORD THE PAYMENT\*\*



Handle payments and keep pending bills accessible.



<br>↓<br>



\*\*05 — REVIEW THE BUSINESS\*\*



Use sales history, discount records and reports to review activity.



</div>



\---



\## Features



\### 01. Game operations



\- Regular, private, hourly and century game modes.

\- Active table session management.

\- Time-based and configured-rate billing.

\- Game completion and early-quit handling.

\- Required reasons for quitting games.

\- Automatic bill generation after completed games.



\### 02. Billing and payments



\- Automatic bills from completed game sessions.

\- Dedicated pending-bills workspace.

\- Payment recording and transaction details.

\- Discount application and history.

\- Individual bill details.

\- Organized sales records.



\### 03. Customer management



\- Create and manage customer records.

\- Keep customer information accessible.

\- Integrate customer records into everyday club operations.



\### 04. Business reporting



\- Table-wise sales reports.

\- Sales history.

\- Quit-game history.

\- Discount history.

\- Combined business reports.

\- PDF report generation.



\### 05. Administration and access control



\- Dedicated Admin and Staff roles.

\- Separate dashboards for different responsibilities.

\- Administrator-controlled pricing.

\- Restricted access to administrative functions.

\- Account password management.



\---



\# Application Showcase



The following are actual screenshots captured from the running application.



\## Administration



<details open>

<summary><strong>01 — Management workspace</strong></summary>

<br>



<table>

<tr>

<td width="50%" valign="top">



\*\*Administrator Dashboard\*\*



<img src="screenshots/01-admin-dashboard.png" width="100%" alt="Administrator Dashboard">



</td>

<td width="50%" valign="top">



\*\*Staff Dashboard\*\*



<img src="screenshots/02-staff-dashboard.png" width="100%" alt="Staff Dashboard">



</td>

</tr>

<tr>

<td width="50%" valign="top">



\*\*Price Management\*\*



<img src="screenshots/03-price-management.png" width="100%" alt="Price Management">



</td>

<td width="50%" valign="top">



\*\*Table Sales Report\*\*



<img src="screenshots/04-tables-sales-report.png" width="100%" alt="Table Sales Report">



</td>

</tr>

<tr>

<td width="50%" valign="top">



\*\*Account Security\*\*



<img src="screenshots/05-change-password.png" width="100%" alt="Change Password">



</td>

<td width="50%"></td>

</tr>

</table>

</details>



<details open>

<summary><strong>02 — Club operations</strong></summary>

<br>



<table>

<tr>

<td width="50%" valign="top">



\*\*Table Play\*\*



<img src="screenshots/06-table-play.png" width="100%" alt="Table Play">



</td>

<td width="50%" valign="top">



\*\*Pending Bills\*\*



<img src="screenshots/07-pending-bills.png" width="100%" alt="Pending Bills">



</td>

</tr>

<tr>

<td width="50%" valign="top">



\*\*Customer Management\*\*



<img src="screenshots/08-customer-management.png" width="100%" alt="Customer Management">



</td>

<td width="50%"></td>

</tr>

</table>

</details>



<details open>

<summary><strong>03 — Records and reporting</strong></summary>

<br>



<table>

<tr>

<td width="50%" valign="top">



\*\*Quit Games History\*\*



<img src="screenshots/09-quit-games-history.png" width="100%" alt="Quit Games History">



</td>

<td width="50%" valign="top">



\*\*Sales History\*\*



<img src="screenshots/10-sales-history.png" width="100%" alt="Sales History">



</td>

</tr>

<tr>

<td width="50%" valign="top">



\*\*Discount History\*\*



<img src="screenshots/11-discount-history.png" width="100%" alt="Discount History">



</td>

<td width="50%" valign="top">



\*\*Combined PDF Report\*\*



<img src="screenshots/12-combined-report-pdf.png" width="100%" alt="Combined Business Report">



</td>

</tr>

</table>

</details>



\---



\## Technology



| Technology | Role |

|:--|:--|

| \*\*Python 3.14\*\* | Application logic |

| \*\*Django 5.2\*\* | Backend framework |

| \*\*SQLite\*\* | Relational database |

| \*\*HTML5\*\* | Page structure |

| \*\*CSS3\*\* | Interface styling |

| \*\*JavaScript\*\* | Frontend interactions |

| \*\*ReportLab\*\* | PDF generation |

| \*\*python-dotenv\*\* | Environment configuration |



\## Project structure



The project is organized into focused Django applications, each responsible for a specific part of the system.



```text

snooker-club-management-system/

│

├── apps/

│   ├── accounts/       Authentication and user roles

│   ├── billing/        Bills, payments and discounts

│   ├── customers/      Customer management

│   ├── play/           Game sessions and operations

│   ├── reports/        Business reporting

│

│   └── tables/       Table and pricing management

├── config/             Django project configuration

├── screenshots/        Application screenshots

├── static/             Static assets

├── templates/          HTML templates

│

├── .env.example

├── .gitignore

├── manage.py

└── requirements.txt

```



\---



\## Getting started



Follow these steps to run the application locally on Windows.



\### Prerequisites



\- Python 3.14 or a compatible Python version.

\- Git.

\- Windows PowerShell.



\### 1. Clone the repository



```powershell

git clone https://github.com/mominbuilds/snooker-club-management-system.git

cd snooker-club-management-system

```



\### 2. Create and activate a virtual environment



```powershell

py -m venv venv

.\\venv\\Scripts\\Activate.ps1

```



\### 3. Install dependencies



```powershell

py -m pip install -r requirements.txt

```



\### 4. Configure environment variables



Create your local environment file:



```powershell

Copy-Item .env.example .env

```



Generate a Django secret key:



```powershell

py -c "from django.core.management.utils import get\_random\_secret\_key; print(get\_random\_secret\_key())"

```



Open `.env` and replace the placeholder `SECRET\_KEY` with the generated value.



Keep your `.env` file private. It is excluded from version control.



\### 5. Apply database migrations



```powershell

py manage.py migrate

```



\### 6. Create an administrator account



```powershell

py manage.py createsuperuser

```



\### 7. Run the application



```powershell

py manage.py runserver

```



Open:



\*\*http://127.0.0.1:8000/\*\*



\---



\## Testing



The complete automated test suite has successfully passed.



<div align="center">



\# 157 / 157



\*\*TESTS PASSED\*\*



</div>



Run the tests yourself:



```powershell

py manage.py test

```



\---



\## What I learned building this project



This project involved more than creating pages and connecting database models. It provided practical experience with:



\- Structuring a multi-app Django project.

\- Designing relational database models and migrations.

\- Implementing authentication and role-based permissions.

\- Building connected game and billing workflows.

\- Managing business records and generating PDF reports.

\- Writing automated tests for application behaviour and access control.



It was an opportunity to work through the details of turning a real-world business workflow into a functioning software application.



\---



\## About the developer



<div align="center">



\### MOMIN KHAN



\*\*Python \& Django Developer\*\*  

BS Artificial Intelligence Student · Aspiring AI Engineer



I build practical software with Python and Django, with a growing interest in backend engineering and AI-powered applications.



<br>



\[GitHub](https://github.com/mominbuilds)



<br>



\---



\*\*SNOOKER CLUB MANAGEMENT SYSTEM\*\*



\*Built with Python. Developed with Django.\*



</div>

