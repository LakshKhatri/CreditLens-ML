"""Local, session-only interface to the existing saved-model functions."""
import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Credit Card Approval | Model Lab", page_icon="?", layout="wide")
try:
    import predict as backend
except Exception:
    st.error("The saved model could not be loaded. Check that the models folder is present "
             "and launch with this project's virtual environment. See documentation/PROJECT_STATUS_HISTORY.md.")
    st.stop()

# Presentation metadata only; validation and all model calculations stay in predict.py.
FIELDS = {
    "reports": ("Derogatory credit reports", "Count of major derogatory credit-history reports. Nonnegative whole number."),
    "age": ("Age (years)", "Years, including fractions: 30.75 means 30 years and 9 months. Values below 1 are treated as missing by the model."),
    "income": ("Annual income (USD)", "Enter annual US dollars, not monthly income. For example, 23150 means USD 23,150 per year. Gross/net and household/individual basis are not established."),
    "owner": ("Owns their home", "Whether the applicant owns their home, using the recorded yes/no categories."),
    "selfemp": ("Self-employed", "Whether the applicant is self-employed, using the recorded yes/no categories."),
    "dependents": ("Dependents (recorded value)", "Nonnegative whole number. Sources disagree about a possible offset of one. Keep the recorded value; do not add or subtract one."),
    "months": ("Time at current address (months)", "Nonnegative whole months at the current residential address, not employment duration or credit-history length."),
    "majorcards": ("Major cards (recorded 0/1 code)", "Keep the dataset's 0/1 code. Documentation calls this a count, but whether 1 means exactly one or at least one is unresolved."),
    "active": ("Active credit accounts", "Nonnegative whole count of active credit accounts; not documented as exclusively credit cards.")
}
NUMERIC = {"reports", "age", "income", "dependents", "months", "majorcards", "active"}
# Same documented training example as predict.py, CSV index 647. Values here are UI units.
EXAMPLE_FORM = {
    "reports": 2.0, "age": 30.75, "income": 23150.0, "owner": "no",
    "selfemp": "no", "dependents": 1.0, "months": 17.0,
    "majorcards": 1, "active": 8.0
}


def to_model_units(values):
    """Convert annual USD once at the form-to-backend boundary, including subsets."""
    result = values.copy()
    if "income" in result and result["income"] is not None:
        result["income"] /= 10000.0
    return result


def to_display_value(feature, value):
    if value is None:
        return "Not provided (imputed)"
    if feature == "income":
        return f"USD {value * 10000:,.2f} / year"
    if isinstance(value, (int, float)):
        return f"{value:g}"
    return value.capitalize()


def load_example():
    # Callback runs before widgets are created; it changes the draft, not the baseline.
    for feature, value in EXAMPLE_FORM.items():
        st.session_state[f"applicant_{feature}"] = value


def input_field(feature, prefix, default=None):
    label, help_text = FIELDS[feature]
    key = f"{prefix}_{feature}"
    if key not in st.session_state:
        st.session_state[key] = default
    if feature in ("owner", "selfemp"):
        return st.selectbox(label, ["no", "yes"], index=None, key=key,
                            format_func=str.capitalize, placeholder="Choose Yes or No", help=help_text)
    if feature == "majorcards":
        return st.selectbox(label, [0, 1, None], index=None, key=key,
                            format_func=lambda x: "Not provided (impute)" if x is None else str(x),
                            placeholder="Choose a code or leave missing", help=help_text)
    # No invented domain limits: the existing backend validates values on submission.
    return st.number_input(label, value=None, step=0.01 if feature in ("age", "income") else 1.0,
                           format="%.2f" if feature in ("age", "income") else "%g",
                           key=key, placeholder="Leave blank if unknown", help=help_text)


def validation_message(error):
    message = str(error)
    for feature in sorted(FIELDS, key=len, reverse=True):
        if message.startswith(feature + ":"):
            message = FIELDS[feature][0] + message[len(feature):]
            break
    st.error("Please check the application. " + message)


def show_imputation(explanation):
    rows = [row for row in explanation["contributions"] if row["imputed"]]
    for row in rows:
        feature = row["input_feature"]
        reason = "Age below 1 was treated as missing" if row["imputation_reason"] == "age_below_1" else FIELDS[feature][0] + " was not provided"
        st.info(f"{reason}. The saved training median "
                f"({to_display_value(feature, row['value_after_imputation'])}) was substituted. "
                "This is a model substitute, not a known applicant fact.")


def show_explanation(explanation):
    st.subheader("What contributed to this model score?")
    st.write("Bars to the right push the score toward approval; bars to the left push it "
             "toward rejection, relative to the model's reference values.")
    data = pd.DataFrame([
        {"Input": FIELDS[row["input_feature"]][0],
         "Contribution": row["contribution"],
         "Direction": "Toward approval" if row["contribution"] > 0 else
                      "Toward rejection" if row["contribution"] < 0 else "Zero at this input"}
        for row in explanation["contributions"]
    ])
    chart = alt.Chart(data).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("Contribution:Q", title="Contribution to approval probability (percentage points)"),
        y=alt.Y("Input:N", sort=alt.SortField(field="Contribution", order="descending"), title=None),
        color=alt.Color("Direction:N", scale=alt.Scale(
            domain=["Toward approval", "Toward rejection", "Zero at this input"],
            range=["#237c77", "#ae6345", "#8a929b"]), legend=alt.Legend(title=None, orient="bottom")),
        tooltip=["Input:N", alt.Tooltip("Contribution:Q", format="+.4f"), "Direction:N"]
    )
    zero = alt.Chart(pd.DataFrame({"zero": [0]})).mark_rule(color="#64748b").encode(x="zero:Q")
    st.altair_chart((chart + zero).properties(height=340), width="stretch")
    st.caption(explanation["interpretation"])
    positive = explanation["largest_positive_contributions"]
    negative = explanation["largest_negative_contributions"]
    left, right = st.columns(2)
    for column, title, rows in [(left, "Largest pushes toward approval", positive),
                                (right, "Largest pushes toward rejection", negative)]:
        with column:
            st.markdown(f"**{title}**")
            if not rows:
                st.write("None at these inputs.")
            for row in rows:
                st.write(f"{FIELDS[row['input_feature']][0]}: {row['contribution']:+.4f}")
    st.caption(f"Reference approval probability: {explanation['intercept']:.4f}%. "
               "Reference probability plus contributions gives this prediction.")



def show_prediction():
    prediction = st.session_state["prediction"]
    st.subheader("Model prediction: " + prediction["predicted_outcome"])
    first, second = st.columns(2)
    first.metric("Model-estimated approval probability", f"{prediction['approval_probability']:.4%}")
    second.metric("Saved decision threshold", f"{prediction['threshold']:.0%}")
    st.caption("Approved means the model probability meets or exceeds its saved threshold. "
               "Results refer to the last successfully submitted applicant; draft edits do not update them.")
    with st.expander("Submitted applicant"):
        st.table(pd.DataFrame([
            {"Input": FIELDS[f][0], "Submitted value": to_display_value(f, v)}
            for f, v in st.session_state["baseline"].items()
        ]))
    show_imputation(st.session_state["explanation"])
    show_explanation(st.session_state["explanation"])


def show_comparison(result):
    st.subheader("Hypothetical comparison")
    left, middle, right = st.columns(3)
    left.metric("Original probability", f"{result['original']['approval_probability']:.4%}")
    middle.metric("Updated probability", f"{result['updated']['approval_probability']:.4%}")
    right.metric("Change (percentage points)", f"{result['probability_change_percentage_points']:+.4f}")
    st.write(f"**Original model prediction:** {result['original']['predicted_outcome']} "
             f"(label {result['original']['predicted_label']})  |  "
             f"**Updated model prediction:** {result['updated']['predicted_outcome']} "
             f"(label {result['updated']['predicted_label']})")
    st.write(f"**Label changed:** {'Yes' if result['label_changed'] else 'No'}  |  "
             f"**Saved threshold:** {result['threshold']:.0%}")
    rows = [{"Input": FIELDS[f][0], "Original": to_display_value(f, values["original"]),
             "Hypothetical": to_display_value(f, values["updated"]),
             "Value changed": "Yes" if values["original"] != values["updated"] else "No"}
            for f, values in result["changes"].items()]
    if rows:
        st.table(pd.DataFrame(rows))
    else:
        st.info("No inputs were changed. This compares the baseline with itself.")
    for version in ("original", "updated"):
        fields = result["imputed_fields"][version]
        if fields:
            st.info(f"{version.capitalize()} application: saved training medians were used for "
                    + ", ".join(FIELDS[f][0] for f in fields)
                    + ". These are substitutes, not known applicant facts.")
    st.caption("This is the last submitted comparison. Draft scenario edits take effect when you "
               "choose Compare scenario. The baseline stays unchanged. Hypothetical model changes "
               "are not causal effects, financial advice, or guaranteed real-world approval.")


def model_information():
    with st.expander("About this model ? evaluation & limitations"):
        metadata = backend._ARTIFACT["metadata"]
        dataset = metadata["dataset"]
        st.write(f"{metadata['model_name']} trained on {dataset['training_rows']:,} rows, "
                 f"({dataset.get('training_synthetic_rows', 0):,} synthetic used). Final evaluation uses {dataset['original_test_rows']} "
                 "original held-out applications. Target: recorded application outcome.")
        st.caption(f"CSV: {dataset['rows']:,} rows. Excluded synthetic rows: "
                   f"{dataset.get('excluded_synthetic_rows', 0):,}; parent links could not be verified.")
        a, b, c = st.columns(3)
        a.metric("Test accuracy", f"{metadata['evaluation']['accuracy']:.1%}")
        b.metric("Test balanced accuracy", f"{metadata['evaluation']['balanced_accuracy']:.1%}")
        c.metric("Test ROC-AUC", f"{metadata['evaluation']['roc_auc']:.3f}")
        st.caption("Rounded results recorded in documentation/PROJECT_STATUS_HISTORY.md and the saved notebook. "
                   "These describe overall evaluation on many applicants, not the approval probability "
                   "of an individual. No evaluation is rerun here.")
        st.write(f"The saved decision threshold is {float(backend._ARTIFACT['threshold']):.0%}. "
                 "Missing numerical inputs use saved training medians. Ages below 1 become missing. "
                 "Expenditure and share were excluded because of potential outcome leakage.")
        st.write("Income is annual USD, converted into USD 10,000 units for the model. Gross/net, "
                 "household/individual, and inflation-adjustment bases are unspecified. Dependents "
                 "has conflicting source definitions; major cards is restricted to its recorded 0/1 "
                 "code with unresolved count semantics. Unusual scenarios may lie outside representative "
                 "training inputs. Probabilities are model estimates, not guaranteed approval rates.")
        st.caption("Source records: documentation/PROJECT_STATUS_HISTORY.md, credit_card_approval.ipynb, and the saved artifact. "
                   "The app keeps applicant data only in the current local session; it does not write "
                   "applicants to disk or send them to external services.")


def main():
    st.markdown("""<style>
        .block-container {max-width: 1160px; padding-top: 2.8rem; padding-bottom: 3rem;}
        h1 {letter-spacing: -0.035em;}
        [data-testid="stMetric"] {background: #f1f5f6; padding: 1rem; border-radius: 10px;}
        [data-testid="stMetricValue"] {color: #165d59;}
        </style>""", unsafe_allow_html=True)
    st.caption("MODEL LAB  /  CREDIT CARD APPROVAL")
    st.title("Explore a model's decision")
    st.write("Submit an applicant, understand the score, and compare a hypothetical scenario.")
    st.info("Educational model trained on historical data. This is not a bank decision or financial advice.")
    prediction_tab, scenario_tab = st.tabs(["Applicant & prediction", "What-if comparison"])
    with prediction_tab:
        st.subheader("Applicant details")
        st.button("Load example applicant", on_click=load_example,
                  help="Fill the draft with the documented training example. Submit it to set the baseline.")
        st.caption("Enter income in annual US dollars. Leave unknown numerical fields blank to use "
                   "the saved training median. All other values use the dataset's recorded coding.")
        with st.form("applicant_form"):
            columns = st.columns(3)
            draft = {}
            for index, feature in enumerate(FIELDS):
                with columns[index % 3]:
                    draft[feature] = input_field(feature, "applicant")
            submitted = st.form_submit_button("Predict application", type="primary")
        if submitted:
            try:
                applicant = to_model_units(draft)
                prediction = backend.predict_application(applicant)
                explanation = backend.explain_application(applicant)
            except (ValueError, TypeError, OverflowError) as error:
                validation_message(error)
            except Exception:
                st.error("The model could not process this application. Check the local setup "
                         "and try again. The previous successful applicant is still the baseline.")
            else:
                st.session_state["baseline"] = applicant.copy()
                st.session_state["prediction"] = prediction
                st.session_state["explanation"] = explanation
                st.session_state.pop("scenario_result", None)
                # Reset scenario widgets only on successful baseline submission, before rendering them.
                for key in list(st.session_state):
                    if key.startswith("scenario_"):
                        del st.session_state[key]
                st.success("Applicant submitted. Previous scenario results have been cleared.")
        if "baseline" in st.session_state:
            st.divider()
            show_prediction()
    with scenario_tab:
        st.subheader("Compare hypothetical inputs")
        st.write("Choose inputs to change from the last successfully submitted applicant. "
                 "This explores model behavior; it does not recommend changes to personal attributes or accounts.")
        if "baseline" not in st.session_state:
            st.info("Submit an applicant in the first tab to establish a baseline.")
        else:
            selected = st.multiselect("Inputs to change", list(FIELDS), key="scenario_selected",
                                      format_func=lambda f: FIELDS[f][0])
            with st.form("scenario_form"):
                values = {}
                columns = st.columns(2)
                for index, feature in enumerate(selected):
                    default = st.session_state["baseline"][feature]
                    if feature == "income" and default is not None:
                        default *= 10000.0
                    if feature in NUMERIC and feature != "majorcards" and default is not None:
                        default = float(default)
                    with columns[index % 2]:
                        values[feature] = input_field(feature, "scenario", default)
                compare = st.form_submit_button("Compare scenario", type="primary")
            if compare:
                st.session_state.pop("scenario_result", None)
                try:
                    st.session_state["scenario_result"] = backend.what_if_application(
                        st.session_state["baseline"], to_model_units(values))
                except (ValueError, TypeError, OverflowError) as error:
                    validation_message(error)
                except Exception:
                    st.error("The comparison could not be completed. Check the local setup and try again.")
            if "scenario_result" in st.session_state:
                show_comparison(st.session_state["scenario_result"])
    st.divider()
    model_information()


if __name__ == "__main__":
    main()
