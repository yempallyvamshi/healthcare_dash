from flask import Flask, render_template, request, send_file
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import io

app = Flask(__name__)

# ---------------- Load Excel ---------------- #
excel_path = "Healthcare_Analytics_Sample_Data_v3.xlsx"
df_projects = pd.read_excel(excel_path, sheet_name="Projects")
df_people = pd.read_excel(excel_path, sheet_name="People")
df_attrition = pd.read_excel(excel_path, sheet_name="Attrition")

def fig_to_html(fig):
    return pio.to_html(fig, full_html=False)

def style_table(df):
    return df.to_html(
        classes="table table-bordered table-striped table-hover text-center align-middle",
        index=False,
        justify="center"
    )

# ---------------- HOME ---------------- #
@app.route("/")
def home():
    return render_template("index.html")

# ---------------- PROJECTS ---------------- #
@app.route("/projects")
def projects():
    year = request.args.get("year", "2024")
    df = df_projects.copy()

    # Ensure Month is proper datetime
    df["Month"] = pd.to_datetime(df["Month"], errors="coerce")
    df = df[df["Month"].dt.year == int(year)]

    # KPIs
    total_forecast = df["Forecast"].sum()
    total_achieved = df["Achievement"].sum()
    achievement_pct = round((total_achieved / total_forecast) * 100, 2) if total_forecast else 0
    forecast_left = total_forecast - total_achieved

    # Current Month
    current_month = df["Month"].max()
    df_curr = df[df["Month"] == current_month]
    curr_forecast = df_curr["Forecast"].sum()
    curr_achieved = df_curr["Achievement"].sum()
    mtd_ach_pct = round((curr_achieved / curr_forecast) * 100, 2) if curr_forecast else 0
    left_to_complete = curr_forecast - curr_achieved
    days_left = 9  # placeholder
    required_output = round(left_to_complete / days_left, 0) if days_left > 0 else 0

    # Chart: Forecast vs Achievement (bar+line)
    df_group = df.groupby("Month")[["Forecast", "Achievement"]].sum().reset_index()
    fig1 = go.Figure()
    fig1.add_bar(x=df_group["Month"].dt.strftime("%b"), y=df_group["Forecast"], 
                 name="Forecast", text=df_group["Forecast"], textposition="outside")
    fig1.add_scatter(x=df_group["Month"].dt.strftime("%b"), y=df_group["Achievement"], 
                     mode="lines+markers+text", name="Achievement", 
                     text=df_group["Achievement"], textposition="top center")
    fig1.update_layout(title=f"Forecast vs Achievement by Month - {year}")
    chart1 = fig_to_html(fig1)

    # Chart: Client Scope
    fig2 = px.pie(df, names="Client", values="Forecast", hole=0.3, title="Coding Scope (Client-wise)")
    fig2.update_traces(textinfo="percent+label")
    chart2 = fig_to_html(fig2)

    # Table 1: Client Summary
    df_table1 = df.groupby("Client")[["Forecast", "Achievement"]].sum().reset_index()
    df_table1["Achieved%"] = round((df_table1["Achievement"] / df_table1["Forecast"]) * 100, 2)
    table1_html = style_table(df_table1)

    # Table 2: Client × Month Pivot (Forecast, Achievement, % side by side)
    df["Achieved%"] = (df["Achievement"] / df["Forecast"] * 100).round(2)
    df["Month_short"] = df["Month"].dt.strftime("%b")

    df_pivot = df.pivot_table(
        index="Client",
        columns="Month_short",
        values=["Forecast", "Achievement", "Achieved%"],
        aggfunc="sum"
    ).fillna(0)

    # Reorder columns Jan–Dec
    month_order = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    new_cols = []
    for m in month_order:
        for metric in ["Forecast", "Achievement", "Achieved%"]:
            if (metric, m) in df_pivot.columns:
                new_cols.append((metric, m))
    df_pivot = df_pivot[new_cols]

    # Flatten column names like "Forecast (Jan)"
    df_pivot.columns = [f"{metric} ({month})" for metric, month in df_pivot.columns]
    df_pivot = df_pivot.reset_index()

    table2_html = style_table(df_pivot)

    return render_template("projects.html", year=year,
                           total_forecast=total_forecast, total_achieved=total_achieved,
                           achievement_pct=achievement_pct, forecast_left=forecast_left,
                           curr_forecast=curr_forecast, curr_achieved=curr_achieved,
                           mtd_ach_pct=mtd_ach_pct, left_to_complete=left_to_complete,
                           days_left=days_left, required_output=required_output,
                           chart1=chart1, chart2=chart2,
                           table1=table1_html, table2=table2_html)


# ---------------- PEOPLE ---------------- #
@app.route("/people")
def people():
    location = request.args.get("location", "All")
    df = df_people.copy()
    if location != "All":
        df = df[df["Location"] == location]

    # KPIs
    total_hc = len(df)
    certified = df["Certification"].notna().sum()
    wfo, wfh, hybrid = (df["WorkMode"] == "WFO").sum(), (df["WorkMode"] == "WFH").sum(), (df["WorkMode"] == "Hybrid").sum()
    on_notice = 18  # placeholder

    # Charts
    fig1 = px.pie(df, names="Designation", title="Designation wise HC", hole=0.3)
    fig1.update_traces(textinfo="percent+label")
    chart1 = fig_to_html(fig1)

    fig2 = px.bar(df.groupby("WorkMode").size().reset_index(name="Count"),
                  x="WorkMode", y="Count", text_auto=True, title="WFH/WFO/Hybrid HC")
    chart2 = fig_to_html(fig2)

    fig3 = px.bar(df.groupby("Location").size().reset_index(name="Count"),
                  x="Location", y="Count", text_auto=True, title="Location wise HC")
    chart3 = fig_to_html(fig3)

    fig4 = px.bar(df.groupby("Certification").size().reset_index(name="Count"),
                  x="Certification", y="Count", text_auto=True, title="Certification wise HC")
    chart4 = fig_to_html(fig4)

    # Table
    df_table = df.groupby(["Location", "Designation"]).size().reset_index(name="HC")
    table_html = style_table(df_table)

    return render_template("people.html", location=location,
                           total_hc=total_hc, certified=certified, wfo=wfo, wfh=wfh,
                           hybrid=hybrid, on_notice=on_notice,
                           chart1=chart1, chart2=chart2, chart3=chart3, chart4=chart4,
                           table=table_html)

# ---------------- ATTRITION ---------------- #
@app.route("/attrition")
def attrition():
    df = df_attrition.copy()
    df["DOJ"] = pd.to_datetime(df["DOJ"])
    df["LWD"] = pd.to_datetime(df["LWD"])
    df["Tenure_Days"] = (df["LWD"] - df["DOJ"]).dt.days

    # KPIs
    total_attritions = len(df)
    avg_tenure = round(df["Tenure_Days"].mean()/30, 1) if total_attritions else 0
    on_notice = (df["Status"] == "On Notice").sum()
    resigned = (df["Status"] == "Resigned").sum()

    # Charts
    df["Month"] = df["LWD"].dt.to_period("M").astype(str)
    fig1 = px.line(df.groupby("Month").size().reset_index(name="Attrition"),
                   x="Month", y="Attrition", markers=True, text="Attrition",
                   title="Month-on-Month Attrition")
    chart1 = fig_to_html(fig1)

    fig2 = px.pie(df, names="Reason", title="Reason wise Attrition")
    fig2.update_traces(textinfo="percent+label")
    chart2 = fig_to_html(fig2)

    fig3 = px.bar(df.groupby("ImmediateSupervisor").size().reset_index(name="Count"),
                  x="ImmediateSupervisor", y="Count", text_auto=True,
                  title="Supervisor wise Attrition")
    chart3 = fig_to_html(fig3)

    fig4 = px.bar(df.groupby("FunctionalSupervisor").size().reset_index(name="Count"),
                  x="FunctionalSupervisor", y="Count", text_auto=True,
                  title="Functional Supervisor wise Attrition")
    chart4 = fig_to_html(fig4)

    # Table
    df_table = df[["EmpID", "ImmediateSupervisor", "FunctionalSupervisor", "Reason", "Status", "DOJ", "LWD", "Tenure_Days"]]
    table_html = style_table(df_table)

    return render_template("attrition.html",
                           total_attritions=total_attritions, avg_tenure=avg_tenure,
                           on_notice=on_notice, resigned=resigned,
                           chart1=chart1, chart2=chart2, chart3=chart3, chart4=chart4,
                           table=table_html)

# ---------------- DOWNLOAD ---------------- #
@app.route("/download/<page>")
def download(page):
    output = io.BytesIO()

    if page == "projects-summary":
        df = df_projects.groupby("Client")[["Forecast", "Achievement"]].sum().reset_index()
        df["Achieved%"] = round((df["Achievement"] / df["Forecast"]) * 100, 2)
    elif page == "projects-pivot":
        df = df_projects.pivot_table(index="Client", columns="Month", values=["Forecast", "Achievement"], aggfunc="sum").fillna(0)
        df.columns = [f"{metric}_{month}" for metric, month in df.columns]
        df = df.reset_index()
    elif page == "people":
        df = df_people.groupby(["Location", "Designation"]).size().reset_index(name="HC")
    elif page == "attrition":
        df = df_attrition[["EmpID", "ImmediateSupervisor", "FunctionalSupervisor", "Reason", "Status", "DOJ", "LWD"]]
        df["Tenure_Days"] = (pd.to_datetime(df["LWD"]) - pd.to_datetime(df["DOJ"])).dt.days
    else:
        return "Invalid page", 400

    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")

    output.seek(0)
    return send_file(output, as_attachment=True, download_name=f"{page}.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

if __name__ == "__main__":
    app.run(debug=True)
