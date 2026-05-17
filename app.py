import os
import pandas as pd
import plotly.express as px

from flask import (
    Flask,
    render_template,
    request,
    send_file,
    redirect,
    url_for
)

from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt

from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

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

        return f"ERROR: {str(e)}"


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

        return f"ERROR: {str(e)}"


# ---------------------------------------------------
# VISUALIZATION
# ---------------------------------------------------

@app.route("/visualize", methods=["POST"])
@login_required
def visualize():

    try:

        filename = request.form["filename"]

        chart_type = request.form["chart_type"]

        column = request.form["column"]

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        # READ FILE

        if filename.endswith(".csv"):

            df = pd.read_csv(filepath)

        else:

            df = pd.read_excel(filepath)

        # LIMIT HUGE DATASETS

        if len(df) > 3000:

            df = df.sample(3000)

        insight_message = ""

        fig = None

        # ------------------------------------------------
        # HISTOGRAM
        # ------------------------------------------------

        if chart_type == "histogram":

            fig = px.histogram(

                df,

                x=column,

                nbins=30,

                marginal="box",

                color_discrete_sequence=["#38bdf8"]

            )

            fig.update_xaxes(
                title_text=column
            )

            fig.update_yaxes(
                title_text="Frequency"
            )

            insight_message = (
                f"Histogram shows frequency distribution "
                f"of '{column}'."
            )

        # ------------------------------------------------
        # BAR CHART
        # ------------------------------------------------

        elif chart_type == "bar":

            value_counts = (
                df[column]
                .astype(str)
                .value_counts()
                .head(15)
            )

            fig = px.bar(

                x=value_counts.index,

                y=value_counts.values,

                color=value_counts.values,

                color_continuous_scale="Blues"

            )

            fig.update_xaxes(
                title_text=column
            )

            fig.update_yaxes(
                title_text="Count"
            )

            insight_message = (
                f"Bar chart compares top values in '{column}'."
            )

        # ------------------------------------------------
        # LINE CHART
        # ------------------------------------------------

        elif chart_type == "line":

            if pd.api.types.is_numeric_dtype(df[column]):

                limited_df = df[[column]].dropna().head(50)

                fig = px.line(

                    limited_df,

                    y=column,

                    markers=True,

                    title=f"Trend of {column}"

                )

                fig.update_xaxes(
                    title_text="Index"
                )

                fig.update_yaxes(
                    title_text=column
                )

                insight_message = (
                    f"Line chart shows clean trend analysis "
                    f"for '{column}'."
                )

            else:

                return (
                    "Line chart requires numeric column."
                )

        # ------------------------------------------------
        # SCATTER PLOT
        # ------------------------------------------------

        elif chart_type == "scatter":

            numeric_cols = df.select_dtypes(
                include="number"
            ).columns

            if len(numeric_cols) >= 2:

                fig = px.scatter(

                    df,

                    x=numeric_cols[0],

                    y=numeric_cols[1],

                    color=numeric_cols[1]

                )

                fig.update_xaxes(
                    title_text=numeric_cols[0]
                )

                fig.update_yaxes(
                    title_text=numeric_cols[1]
                )

                insight_message = (
                    "Scatter plot shows relationship "
                    "between numeric columns."
                )

            else:

                return (
                    "Scatter plot requires at least "
                    "2 numeric columns."
                )

        # ------------------------------------------------
        # PIE CHART
        # ------------------------------------------------

        elif chart_type == "pie":

            value_counts = (
                df[column]
                .astype(str)
                .value_counts()
                .head(5)
            )

            fig = px.pie(

                values=value_counts.values,

                names=value_counts.index

            )

            insight_message = (
                "Pie chart shows percentage distribution."
            )

        # ------------------------------------------------
        # BOX PLOT
        # ------------------------------------------------

        elif chart_type == "box":

            if pd.api.types.is_numeric_dtype(df[column]):

                fig = px.box(

                    df,

                    y=column,

                    color_discrete_sequence=["#38bdf8"]

                )

                fig.update_yaxes(
                    title_text=column
                )

                insight_message = (
                    "Box plot helps detect outliers."
                )

            else:

                return (
                    "Box plot requires numeric column."
                )

        # ------------------------------------------------
        # AREA CHART
        # ------------------------------------------------

        elif chart_type == "area":

            if pd.api.types.is_numeric_dtype(df[column]):

                fig = px.area(

                    df.head(100),

                    y=column

                )

                fig.update_xaxes(
                    title_text="Index"
                )

                fig.update_yaxes(
                    title_text=column
                )

                insight_message = (
                    "Area chart shows cumulative trends."
                )

            else:

                return (
                    "Area chart requires numeric column."
                )

        # ------------------------------------------------
        # VIOLIN PLOT
        # ------------------------------------------------

        elif chart_type == "violin":

            if pd.api.types.is_numeric_dtype(df[column]):

                fig = px.violin(

                    df,

                    y=column,

                    box=True

                )

                fig.update_yaxes(
                    title_text=column
                )

                insight_message = (
                    "Violin plot shows density distribution."
                )

            else:

                return (
                    "Violin plot requires numeric column."
                )

        # ------------------------------------------------
        # HEATMAP
        # ------------------------------------------------

        elif chart_type == "heatmap":

            numeric_df = df.select_dtypes(
                include="number"
            )

            if len(numeric_df.columns) >= 2:

                corr = numeric_df.corr()

                fig = px.imshow(

                    corr,

                    text_auto=True,

                    color_continuous_scale="Blues"

                )

                insight_message = (
                    "Heatmap shows correlation between features."
                )

            else:

                return (
                    "Heatmap requires numeric columns."
                )

        else:

            return "Invalid chart type"

        # ------------------------------------------------
        # SAFETY CHECK
        # ------------------------------------------------

        if fig is None:

            return "Chart generation failed."

        # ------------------------------------------------
        # PREMIUM UI
        # ------------------------------------------------

        fig.update_layout(

            paper_bgcolor="#0b1020",

            plot_bgcolor="#111827",

            font_color="white",

            title_font_size=24,

            height=650,

            margin=dict(
                l=40,
                r=40,
                t=60,
                b=80
            )
        )

        fig.update_xaxes(

            showgrid=True,

            gridcolor="rgba(255,255,255,0.1)",

            zeroline=False
        )

        fig.update_yaxes(

            showgrid=True,

            gridcolor="rgba(255,255,255,0.1)",

            zeroline=False
        )

        # ------------------------------------------------
        # HTML GRAPH
        # ------------------------------------------------

        graph_html = fig.to_html(

            full_html=False,

            config={

                "scrollZoom": False,

                "displayModeBar": True,

                "responsive": True
            }
        )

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

            graph_html=graph_html,

            insight_message=insight_message
        )

    except Exception as e:

        return f"ERROR: {str(e)}"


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

        return f"ERROR: {str(e)}"


# ---------------------------------------------------
# DOWNLOAD FILTERED DATA
# ---------------------------------------------------

@app.route("/download_filtered/<filename>")
def download_filtered(filename):

    global filtered_df_global

    try:

        if filtered_df_global is None:

            return "No filtered data available."

        output_path = os.path.join(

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

        return f"Download Error: {str(e)}"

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

    if request.method == "POST":

        email = request.form["email"]

        password = request.form["password"]

        user = User.query.filter_by(
            email=email
        ).first()

        if user and bcrypt.check_password_hash(
            user.password,
            password
        ):

            login_user(user)

            return redirect("/")

        return "Invalid credentials"

    return render_template(
        "login.html"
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