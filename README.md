# Smart Toll System

A web app to manage RFID-based toll collection, built with Flask and MySQL.

## Features

- Dashboard with total owners, vehicles, active cards and collection
- Register vehicle owners and vehicles
- Issue, recharge and block RFID cards
- Toll scan that deducts the fee from the card balance
- Transaction history, filtered by success or failed
- Reports by gate, vehicle type and day

The login page is only a design for now. It does not check a username or password.

## Built with

Python, Flask, MySQL, HTML, CSS, JavaScript

## How to run (Windows)

1. Install Python and MySQL.
2. Create the database: open `schema.sql` in MySQL Workbench and run it once. It creates `smart_toll_db`, all the tables, and sample gates and rates.
3. Open a terminal in this folder and run:

   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```

4. Open `.env` and enter your own MySQL password.
5. Start the app:

   ```
   python app.py
   ```

6. Open http://127.0.0.1:5000
