import os

import pandas as pd
import plotly.express as px
from flask import Flask, redirect, render_template, request, send_file
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager,
    UserMixin,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy

# ---------------------------------------------------
# APP CONFIG
# ---------------------------------------------------

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

app.config["SECRET_KEY"] = "analystbuddysecret"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"

# ---------------------------------------------------
# DATABASE + AUTH
# ---------------------------------------------------

db = SQLAlchemy(app)

bcrypt = Bcrypt(app)

login_manager = LoginManager(app)

login_manager.login_view = "login"

# ---------------------------------------------------
# USER MODEL
# ---------------------------------------------------

class User(db.Model, UserMixin):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(200),
        nullable=False
    )


@login_manager.user_loader
def load_user(user_id):

    return User.query.get(int(user_id))


# ---------------------------------------------------
# GLOBAL FILTERED DATAFRAME
# ---------------------------------------------------

filtered_df_global = None

# ---------------------------------------------------
# HOME
# ---------------------------------------------------

@app.route("/")
def home():

    return render_template("index.html")


# -----------------------------------------------

# ---------------------------------------------------
# ANALYZE DATASET
# ---------------------------------------------------

@app.route("/analyze", methods=["POST"])
@login_required
def analyze():

    try:

        file = request.files["dataset"]

        if file.filename == "":

            return "No file selected"

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            file.filename
        )

        file.save(filepath)

        # READ DATASET

        if file.filename.endswith(".csv"):

            df = pd.read_csv(filepath)

        else:

            df = pd.read_excel(filepath)

        preview_data = df.head(10).to_dict(
            orient="records"
        )

        return render_template(

            "results.html",

            filename=file.filename,

            rows=df.shape[0],

            cols=df.shape[1],

            columns=df.columns.tolist(),

            missing=int(
                df.isnull().sum().sum()
            ),

            duplicate_rows=int(
                df.duplicated().sum()
            ),

            dataset_size=round(
                os.path.getsize(filepath) / 1024,
                2
            ),

            numeric_columns=len(
                df.select_dtypes(
                    include="number"
                ).columns
            ),

            preview_data=preview_data,

            graph_html="none",

            insight_message=""
        )

    except Exception as e:

        return f"ERROR: {e!s}"


# ---------------------------------------------------
# FILTER DATA
# ---------------------------------------------------

@app.route("/filter", methods=["POST"])
@login_required
def filter_data():

    global filtered_df_global

    try:

        filename = request.form["filename"]

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        # READ DATASET

        if filename.endswith(".csv"):

            df = pd.read_csv(filepath)

        else:

            df = pd.read_excel(filepath)

        filtered_df = df.copy()

        # AUTO SMART FILTERS

        for column in df.columns:

            value = request.form.get(column)

            if value and value.strip() != "":

                filtered_df = filtered_df[
                    filtered_df[column]
                    .astype(str)
                    .str.contains(
                        value,
                        case=False,
                        na=False
                    )
                ]

        # SAVE GLOBAL DATA

        filtered_df_global = filtered_df.copy()

        preview_data = filtered_df.head(20).to_dict(
            orient="records"
        )

        return render_template(

            "results.html",

            filename=filename,

            rows=filtered_df.shape[0],

            cols=filtered_df.shape[1],

            columns=filtered_df.columns.tolist(),

            missing=int(
                filtered_df.isnull().sum().sum()
            ),

            duplicate_rows=int(
                filtered_df.duplicated().sum()
            ),

            dataset_size=round(
                os.path.getsize(filepath) / 1024,
                2
            ),

            numeric_columns=len(
                filtered_df.select_dtypes(
                    include="number"
                ).columns
            ),

            preview_data=preview_data,

            graph_html="none",

            insight_message=
            "Smart filters applied successfully."

        )

    except Exception as e:

        return f"ERROR: {e!s}"


# ---------------------------------------------------
# VISUALIZATION
# ---------------------------------------------------

@app.route("/visualize", methods=["POST"])
@login_required
def visualize():

    filename = request.form.get("filename")

    chart_type = request.form.get("chart_type")

    selected_columns = request.form.getlist("selected_columns")

    filepath = os.path.join("uploads", filename)

    df = pd.read_csv(filepath)

    insight_message = ""

    try:

        # HISTOGRAM

        if chart_type == "histogram":

            fig = px.histogram(
                df,
                x=selected_columns[0],
                template="plotly_dark"
            )

            insight_message = (
                f"Histogram shows distribution of "
                f"{selected_columns[0]}"
            )

        # BAR CHART

        elif chart_type == "bar":

            fig = px.bar(
                df,
                x=selected_columns[0],
                y=selected_columns[1],
                template="plotly_dark"
            )

            insight_message = (
                f"Bar chart comparing "
                f"{selected_columns[0]} and "
                f"{selected_columns[1]}"
            )

        # LINE CHART

        elif chart_type == "line":

            fig = px.line(
                df,
                y=selected_columns,
                template="plotly_dark"
            )

            insight_message = (
                "Line chart created using "
                "multiple columns."
            )

        # SCATTER

        elif chart_type == "scatter":

            if len(selected_columns) < 2:

                return "Scatter plot requires 2 columns"

            fig = px.scatter(
                df,
                x=selected_columns[0],
                y=selected_columns[1],
                template="plotly_dark"
            )

            insight_message = (
                f"Scatter plot showing relationship between "
                f"{selected_columns[0]} and "
                f"{selected_columns[1]}"
            )

        # PIE CHART

        elif chart_type == "pie":

            value_counts = (
                df[selected_columns[0]]
                .value_counts()
                .reset_index()
            )

            value_counts.columns = ["Category", "Count"]

            fig = px.pie(
                value_counts,
                names="Category",
                values="Count",
                template="plotly_dark"
            )

            insight_message = (
                f"Pie chart showing category distribution "
                f"of {selected_columns[0]}"
            )

        # BOX PLOT

        elif chart_type == "box":

            fig = px.box(
                df,
                y=selected_columns[0],
                template="plotly_dark"
            )

            insight_message = (
                f"Box plot showing outliers in "
                f"{selected_columns[0]}"
            )

        # AREA CHART

        elif chart_type == "area":

            fig = px.area(
                df,
                y=selected_columns,
                template="plotly_dark"
            )

            insight_message = (
                "Area chart generated successfully."
            )

        # VIOLIN PLOT

        elif chart_type == "violin":

            fig = px.violin(
                df,
                y=selected_columns[0],
                template="plotly_dark"
            )

            insight_message = (
                f"Violin plot created for "
                f"{selected_columns[0]}"
            )

        # HEATMAP

        elif chart_type == "heatmap":

            numeric_df = (
                df[selected_columns]
                .select_dtypes(include="number")
            )

            corr = numeric_df.corr()

            fig = px.imshow(
                corr,
                text_auto=True,
                template="plotly_dark"
            )

            insight_message = (
                "Heatmap showing correlations "
                "between numeric columns."
            )

        else:

            return "Invalid chart type"

        # UPDATE LAYOUT

        fig.update_layout(

            paper_bgcolor="#0f172a",

            plot_bgcolor="#0f172a",

            font_color="white",

            height=650
        )

        graph_html = fig.to_html(full_html=False)

        return render_template(

            "results.html",

            graph_html=graph_html,

            insight_message=insight_message,

            filename=filename,

            rows=df.shape[0],

            cols=df.shape[1],

            columns=df.columns,

            preview_data=df.head(10).to_dict(orient="records"),

            missing=df.isnull().sum().sum(),

            duplicate_rows=df.duplicated().sum(),

            numeric_columns=len(
                df.select_dtypes(include="number").columns
            ),

            dataset_size=round(
                os.path.getsize(filepath) / 1024,
                2
            )
        )

    except Exception as e:

        return f"Visualization Error: {e!s}"


# ---------------------------------------------------
# RESET DASHBOARD
# ---------------------------------------------------

@app.route("/reset", methods=["POST"])
def reset_dashboard():

    try:

        filename = request.form["filename"]

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        if filename.endswith(".csv"):

            df = pd.read_csv(filepath)

        else:

            df = pd.read_excel(filepath)

        preview_data = df.head(10).to_dict(
            orient="records"
        )

        return render_template(

            "results.html",

            filename=filename,

            rows=df.shape[0],

            cols=df.shape[1],

            columns=df.columns.tolist(),

            missing=int(
                df.isnull().sum().sum()
            ),

            duplicate_rows=int(
                df.duplicated().sum()
            ),

            dataset_size=round(
                os.path.getsize(filepath) / 1024,
                2
            ),

            numeric_columns=len(
                df.select_dtypes(
                    include="number"
                ).columns
            ),

            preview_data=preview_data,

            graph_html="none",

            insight_message=""
        )

    except Exception as e:

        return f"ERROR: {e!s}"


# ---------------------------------------------------
# DOWNLOAD FILTERED DATA
# ---------------------------------------------------

@app.route("/download_filtered/<filename>")
def download_filtered(filename):

    global filtered_df_global

    try:

        if filtered_df_global is None:

            return "No filtered data available."

        output_path = os.path.join(import os

import pandas as pd
import plotly.express as px
from flask import Flask, redirect, render_template, request, send_file
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager,
    UserMixin,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy

# ---------------------------------------------------
# APP CONFIG
# ---------------------------------------------------

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

app.config["SECRET_KEY"] = "analystbuddysecret"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///users.db"

# ---------------------------------------------------
# DATABASE + AUTH
# ---------------------------------------------------

db = SQLAlchemy(app)

bcrypt = Bcrypt(app)

login_manager = LoginManager(app)

login_manager.login_view = "login"

# ---------------------------------------------------
# USER MODEL
# ---------------------------------------------------


class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(db.String(100), unique=True, nullable=False)

    email = db.Column(db.String(120), unique=True, nullable=False)

    password = db.Column(db.String(200), nullable=False)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ---------------------------------------------------
# GLOBAL FILTERED DATAFRAME
# ---------------------------------------------------

filtered_df_global = None

# ---------------------------------------------------
# HOME
# ---------------------------------------------------


@app.route("/")
def home():
    return render_template("index.html")


# ---------------------------------------------------
# ANALYZE DATASET
# ---------------------------------------------------


@app.route("/analyze", methods=["POST"])
@login_required
def analyze():
    try:
        file = request.files["dataset"]

        if file.filename == "":
            return "No file selected"

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)

        file.save(filepath)

        # READ DATASET

        if file.filename.endswith(".csv"):
            df = pd.read_csv(filepath)

        else:
            df = pd.read_excel(filepath)

        preview_data = df.head(10).to_dict(orient="records")

        return render_template(
            "results.html",
            filename=file.filename,
            rows=df.shape[0],
            cols=df.shape[1],
            columns=df.columns.tolist(),
            missing=int(df.isnull().sum().sum()),
            duplicate_rows=int(df.duplicated().sum()),
            dataset_size=round(os.path.getsize(filepath) / 1024, 2),
            numeric_columns=len(df.select_dtypes(include="number").columns),
            preview_data=preview_data,
            graph_html="none",
            insight_message="",
        )

    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e!s}"


# ---------------------------------------------------
# FILTER DATA
# ---------------------------------------------------


@app.route("/filter", methods=["POST"])
@login_required
def filter_data():
    global filtered_df_global

    try:
        filename = request.form["filename"]

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)

        # READ DATASET

        if filename.endswith(".csv"):
            df = pd.read_csv(filepath)

        else:
            df = pd.read_excel(filepath)

        filtered_df = df.copy()

        # AUTO SMART FILTERS

        for column in df.columns:
            value = request.form.get(column)

            if value and value.strip() != "":
                filtered_df = filtered_df[
                    filtered_df[column]
                    .astype(str)
                    .str.contains(value, case=False, na=False)
                ]

        # SAVE GLOBAL DATA

        filtered_df_global = filtered_df.copy()

        preview_data = filtered_df.head(20).to_dict(orient="records")

        return render_template(
            "results.html",
            filename=filename,
            rows=filtered_df.shape[0],
            cols=filtered_df.shape[1],
            columns=filtered_df.columns.tolist(),
            missing=int(filtered_df.isnull().sum().sum()),
            duplicate_rows=int(filtered_df.duplicated().sum()),
            dataset_size=round(os.path.getsize(filepath) / 1024, 2),
            numeric_columns=len(filtered_df.select_dtypes(include="number").columns),
            preview_data=preview_data,
            graph_html="none",
            insight_message="Smart filters applied successfully.",
        )

    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e!s}"


# ---------------------------------------------------
# VISUALIZATION
# ---------------------------------------------------


@app.route("/visualize", methods=["POST"])
@login_required
def visualize():
    filename = request.form.get("filename")

    chart_type = request.form.get("chart_type")

    selected_columns = request.form.getlist("selected_columns")

    filepath = os.path.join("uploads", filename)

    df = pd.read_csv(filepath)

    insight_message = ""

    try:
        # HISTOGRAM

        if chart_type == "histogram":
            fig = px.histogram(df, x=selected_columns[0], template="plotly_dark")

            insight_message = f"Histogram shows distribution of {selected_columns[0]}"

        # BAR CHART

        elif chart_type == "bar":
            fig = px.bar(
                df, x=selected_columns[0], y=selected_columns[1], template="plotly_dark"
            )

            insight_message = (
                f"Bar chart comparing {selected_columns[0]} and {selected_columns[1]}"
            )

        # LINE CHART

        elif chart_type == "line":
            fig = px.line(df, y=selected_columns, template="plotly_dark")

            insight_message = "Line chart created using multiple columns."

        # SCATTER

        elif chart_type == "scatter":
            if len(selected_columns) < 2:
                return "Scatter plot requires 2 columns"

            fig = px.scatter(
                df, x=selected_columns[0], y=selected_columns[1], template="plotly_dark"
            )

            insight_message = (
                f"Scatter plot showing relationship between "
                f"{selected_columns[0]} and {selected_columns[1]}"
            )

        # PIE CHART

        elif chart_type == "pie":
            value_counts = df[selected_columns[0]].value_counts().reset_index()

            value_counts.columns = ["Category", "Count"]

            fig = px.pie(
                value_counts, names="Category", values="Count", template="plotly_dark"
            )

            insight_message = (
                f"Pie chart showing category distribution of {selected_columns[0]}"
            )

        # BOX PLOT

        elif chart_type == "box":
            fig = px.box(df, y=selected_columns[0], template="plotly_dark")

            insight_message = f"Box plot showing outliers in {selected_columns[0]}"

        # AREA CHART

        elif chart_type == "area":
            fig = px.area(df, y=selected_columns, template="plotly_dark")

            insight_message = "Area chart generated successfully."

        # VIOLIN PLOT

        elif chart_type == "violin":
            fig = px.violin(df, y=selected_columns[0], template="plotly_dark")

            insight_message = f"Violin plot created for {selected_columns[0]}"

        # HEATMAP

        elif chart_type == "heatmap":
            numeric_df = df[selected_columns].select_dtypes(include="number")

            corr = numeric_df.corr()

            fig = px.imshow(corr, text_auto=True, template="plotly_dark")

            insight_message = (
                "Heatmap showing correlations between numeric columns."
            )

        else:
            return "Invalid chart type"

        # UPDATE LAYOUT

        fig.update_layout(
            paper_bgcolor="#0f172a",
            plot_bgcolor="#0f172a",
            font_color="white",
            height=650,
        )

        graph_html = fig.to_html(full_html=False)

        return render_template(
            "results.html",
            graph_html=graph_html,
            insight_message=insight_message,
            filename=filename,
            rows=df.shape[0],
            cols=df.shape[1],
            columns=df.columns,
            preview_data=df.head(10).to_dict(orient="records"),
            missing=df.isnull().sum().sum(),
            duplicate_rows=df.duplicated().sum(),
            numeric_columns=len(df.select_dtypes(include="number").columns),
            dataset_size=round(os.path.getsize(filepath) / 1024, 2),
        )

    except Exception as e:  # noqa: BLE001
        return f"Visualization Error: {e!s}"


# ---------------------------------------------------
# RESET DASHBOARD
# ---------------------------------------------------


@app.route("/reset", methods=["POST"])
def reset_dashboard():
    try:
        filename = request.form["filename"]

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)

        if filename.endswith(".csv"):
            df = pd.read_csv(filepath)

        else:
            df = pd.read_excel(filepath)

        preview_data = df.head(10).to_dict(orient="records")

        return render_template(
            "results.html",
            filename=filename,
            rows=df.shape[0],
            cols=df.shape[1],
            columns=df.columns.tolist(),
            missing=int(df.isnull().sum().sum()),
            duplicate_rows=int(df.duplicated().sum()),
            dataset_size=round(os.path.getsize(filepath) / 1024, 2),
            numeric_columns=len(df.select_dtypes(include="number").columns),
            preview_data=preview_data,
            graph_html="none",
            insight_message="",
        )

    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e!s}"


# ---------------------------------------------------
# DOWNLOAD FILTERED DATA
# ---------------------------------------------------


@app.route("/download_filtered/<filename>")
def download_filtered(filename):
    try:
        if filtered_df_global is None:
            return "No filtered data available."

        output_path = os.path.join("uploads", f"filtered_{filename}")

        filtered_df_global.to_csv(output_path, index=False)

        return send_file(output_path, as_attachment=True)

    except Exception as e:  # noqa: BLE001
        return f"Download Error: {e!s}"


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]

        email = request.form["email"]

        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(username=username, email=email, password=hashed_password)

        db.session.add(user)

        db.session.commit()

        return redirect("/login")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)

            return redirect("/")

        else:
            error = "Invalid email or password"

    return render_template("login.html", error=error)


# ---------------------------------------------------
# LOGOUT
# ---------------------------------------------------


@app.route("/logout")
@login_required
def logout():
    logout_user()

    return redirect("/login")


@app.route("/upload")
@login_required
def upload():
    return render_template("upload.html")


# ---------------------------------------------------
# RUN APP
# ---------------------------------------------------

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

    app.run(debug=True)

            "uploads",

            f"filtered_{filename}"
        )

        filtered_df_global.to_csv(

            output_path,

            index=False
        )

        return send_file(

            output_path,

            as_attachment=True
        )

    except Exception as e:

        return f"Download Error: {e!s}"

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]

        email = request.form["email"]

        password = request.form["password"]

        hashed_password = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        user = User(

            username=username,

            email=email,

            password=hashed_password
        )

        db.session.add(user)

        db.session.commit()

        return redirect("/login")

    return render_template(
        "register.html"
    )

@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()

        if user and bcrypt.check_password_hash(
            user.password,
            password
        ):

            login_user(user)

            return redirect("/")

        else:

            error = "Invalid email or password"

    return render_template(
        "login.html",
        error=error
    )
# ---------------------------------------------------
# LOGOUT
# ---------------------------------------------------

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect("/login")

@app.route("/upload")
@login_required
def upload():

    return render_template(
        "upload.html"
    )
# ---------------------------------------------------
# RUN APP
# ---------------------------------------------------

if __name__ == "__main__":

    with app.app_context():

        db.create_all()

    app.run(debug=True)