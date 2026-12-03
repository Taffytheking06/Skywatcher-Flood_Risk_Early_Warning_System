
from flask import Flask, render_template
from database import get_db_connection
import psycopg2.extras

app = Flask(__name__)


@app.route("/")
def dashboard():

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed. Check your database settings."

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        # Total registered citizens
        cursor.execute("SELECT COUNT(*) AS total FROM citizens")
        total_citizens = cursor.fetchone()["total"]

        # Total monitored locations
        cursor.execute("SELECT COUNT(*) AS total FROM locations")
        total_locations = cursor.fetchone()["total"]

        # Total flood alerts
        cursor.execute("SELECT COUNT(*) AS total FROM alerts")
        total_alerts = cursor.fetchone()["total"]

        # Critical alerts
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM alerts
            WHERE risk_level = 'Critical'
        """)
        critical_alerts = cursor.fetchone()["total"]

        # High-risk alerts
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM alerts
            WHERE risk_level = 'High'
        """)
        high_alerts = cursor.fetchone()["total"]

        # Recent flood alerts with location information
        cursor.execute("""
            SELECT
                a.alert_id,
                a.risk_level,
                a.alert_message,
                a.created_at,
                l.state,
                l.district,
                l.city_or_village,
                l.area_name
            FROM alerts a
            JOIN locations l
                ON a.location_id = l.location_id
            ORDER BY a.created_at DESC
            LIMIT 8
        """)
        recent_alerts = cursor.fetchall()

        # Flood risk distribution
        cursor.execute("""
            SELECT risk_level, COUNT(*) AS total
            FROM alerts
            GROUP BY risk_level
        """)
        risk_results = cursor.fetchall()

        cursor.close()

        # Include all risk levels, even if their count is zero
        risk_distribution = {
            "Low": 0,
            "Moderate": 0,
            "High": 0,
            "Critical": 0
        }

        for result in risk_results:
            risk_distribution[result["risk_level"]] = result["total"]

        return render_template(
            "dashboard.html",
            total_citizens=total_citizens,
            total_locations=total_locations,
            total_alerts=total_alerts,
            critical_alerts=critical_alerts,
            high_alerts=high_alerts,
            recent_alerts=recent_alerts,
            risk_distribution=risk_distribution
        )

    except Exception as error:
        print("DASHBOARD ERROR:", repr(error))
        return f"Dashboard error: {error}"

    finally:
        connection.close()


if __name__ == "__main__":
    app.run(debug=True)

