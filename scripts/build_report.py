"""Build the editable academic report using python-docx. Run with document runtime."""
from pathlib import Path
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'documentation'
E=json.loads((OUT/'report-evidence.json').read_text())
M=json.loads((ROOT/'models/credit_card_approval.metadata.json').read_text())
doc=Document()
s=doc.sections[0]
s.page_width=Inches(8.27);s.page_height=Inches(11.69)
s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
s.header_distance=s.footer_distance=Inches(.45)
for name in ['Normal','Title','Subtitle','Heading 1','Heading 2','Heading 3','Caption','Header','Footer']:
    st=doc.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
    st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Times New Roman')
    for attr in ['asciiTheme','hAnsiTheme','eastAsiaTheme','cstheme']:
        st._element.get_or_add_rPr().rFonts.attrib.pop(qn('w:'+attr),None)
    for border in st.element.xpath('./w:pPr/w:pBdr'):
        border.getparent().remove(border)
    st.paragraph_format.line_spacing=1.5
doc.styles['Normal'].font.size=Pt(12)
doc.styles['Normal'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
doc.styles['Normal'].paragraph_format.space_after=Pt(7)
for name,size in [('Title',20),('Heading 1',16),('Heading 2',14),('Heading 3',12),('Caption',10),('Header',9),('Footer',10)]:doc.styles[name].font.size=Pt(size)
for name in ['Heading 1','Heading 2','Heading 3']:
    doc.styles[name].paragraph_format.space_before=Pt(8)
    doc.styles[name].paragraph_format.space_after=Pt(6)
doc.styles['Caption'].paragraph_format.line_spacing=1
doc.styles['Caption'].paragraph_format.space_after=Pt(7)
doc.styles['Title'].paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
header=s.header.paragraphs[0];header.text='CreditLens: Credit Card Approval Prediction Using Machine Learning'
header.alignment=WD_ALIGN_PARAGRAPH.CENTER
footer=s.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
settings=doc.settings.element
update=OxmlElement('w:updateFields');update.set(qn('w:val'),'true');settings.append(update)
figures=[];tables=[]
def p(text,style=None):return doc.add_paragraph(text,style)
def page(title):
    doc.add_page_break()
    heading=doc.add_heading(title,0 if title=='Table of Contents' else 1)
    if title in ['Certificate','Declaration','Acknowledgement','Abstract','Table of Contents','List of Figures and Tables']:
        heading.alignment=WD_ALIGN_PARAGRAPH.CENTER
def sub(title,text):doc.add_heading(title,2);p(text)
def fig(file,caption,width=5.85):
    path=OUT/'figures'/f'{file}.png'
    if not path.exists():path=OUT/'screenshots'/f'{file}.png'
    doc.add_picture(str(path),width=Inches(width));figures.append(caption)
    p(f'Figure {len(figures)}. {caption}','Caption')
def table(caption,headers,rows):
    tables.append(caption);p(f'Table {len(tables)}. {caption}','Caption')
    t=doc.add_table(rows=1,cols=len(headers));t.style='Table Grid'
    for c,text in zip(t.rows[0].cells,headers):c.text=str(text)
    trPr=t.rows[0]._tr.get_or_add_trPr();repeat=OxmlElement('w:tblHeader');trPr.append(repeat)
    for row in rows:
        for c,text in zip(t.add_row().cells,row):c.text=str(text)
    for row in t.rows:
        for c in row.cells:
            for par in c.paragraphs:
                par.paragraph_format.line_spacing=1
                par.paragraph_format.space_after=Pt(4);par.paragraph_format.space_before=Pt(4)
                for run in par.runs:run.font.name='Times New Roman';run.font.size=Pt(11)
    for c in t.rows[0].cells:
        for run in c.paragraphs[0].runs:run.bold=True
    return t

p('ACADEMIC PROJECT REPORT','Subtitle')
p('CreditLens','Title')
p('Credit Card Approval Prediction\nUsing Machine Learning','Title')
p('Submitted in partial fulfilment of the academic project requirements')
p('Submitted By','Heading 2')
table('Student submission details',['Student','Roll number'],[
    ['Laksh Khatri','1024030345'],['Harshvardhan Singh','1024030341'],['Abhiraj Singh','1024030350']])
p('Submitted To','Heading 2');p('Deepti Gupta')
p('December 2026')
p('Implementation-based report with preserved trained models, reproducible evaluation evidence and a deployed React/FastAPI application.')

page('Certificate')
p('This is to certify that the project entitled “CreditLens – Credit Card Approval Prediction Using Machine Learning” has been submitted by Laksh Khatri (1024030345), Harshvardhan Singh (1024030341), and Abhiraj Singh (1024030350) for academic evaluation under the guidance of Deepti Gupta.')
p('The submission documents a working software implementation, its experimental methodology, the saved model artifacts, and the results supported by the project records. It is presented for review and certification by the designated academic authority.')
p('The certificate becomes an institutional attestation only after the authorised signatory has reviewed and signed it.')
p('');p('');p('____________________________')
for line in ['Deepti Gupta','Project Guide','Date: ____________________']:
    p(line).alignment=WD_ALIGN_PARAGRAPH.LEFT
p('');p('');p('____________________________')
for line in ['Authorised academic signatory','Date: ____________________']:
    p(line).alignment=WD_ALIGN_PARAGRAPH.LEFT

page('Declaration')
p('We, Laksh Khatri, Harshvardhan Singh, and Abhiraj Singh, submit this report describing the CreditLens project for academic evaluation. We acknowledge the published methods, software libraries, and dataset sources cited in the report. The implemented system and the accompanying experimental evidence are identified separately from the background literature.')
p('The reported experiment uses the preserved original-application training and test partitions. Results have been checked against saved predictions and model metadata. We do not claim that historical approval labels establish creditworthiness, fairness, or suitability for operational lending decisions.')
p('We understand that this declaration must be reviewed and signed by each student before formal submission.')
for name,roll in [('Laksh Khatri','1024030345'),('Harshvardhan Singh','1024030341'),('Abhiraj Singh','1024030350')]:
    p('');p('____________________________');p(f'{name} – {roll}')
p('Date: ____________________')

page('Acknowledgement')
p('We express our gratitude to Deepti Gupta for providing the academic context and guidance for this project. Preparing CreditLens required us to connect statistical learning, software engineering, and careful interpretation of experimental results.')
p('We acknowledge the authors and maintainers of the AER dataset resources, scikit-learn, CatBoost, XGBoost, NumPy, pandas, FastAPI, React, and Vite. Their published documentation and open-source tools made the implementation and its verification possible.')
p('We also acknowledge the researchers whose work on random forests, extremely randomized trees, and gradient boosting underpins the model families examined here. The literature is used to explain algorithmic foundations; the numerical findings in this report come from the project’s own saved experimental evidence.')
p('The project strengthened our understanding of preprocessing within cross-validation, the difference between probability scores and classification decisions, and the need to communicate the limitations of historical approval data. We are grateful for the opportunity to demonstrate these ideas through an interactive application.')

page('Abstract')
p('CreditLens is an educational credit-card approval prediction system that combines supervised machine learning with an interactive explanation and scenario interface. The target is the recorded acceptance or rejection of an application. Nine features available at application time are used, while expenditure and expenditure share are excluded because they may reveal information associated with the recorded outcome.')
p('The preserved experiment uses 1,055 original training applications and 264 original test applications. Five-fold stratified cross-validation with seed 42 evaluates Logistic Regression, Decision Tree, Random Forest, Extra Trees, XGBoost, and CatBoost. Each candidate produces out-of-fold probabilities; a decision threshold is selected by balanced accuracy. CatBoost is selected at threshold 0.8195131625146552. The saved final test predictions yield accuracy 80.68%, balanced accuracy 84.54%, precision 96.95%, recall 77.56%, F1-score 86.18%, and ROC-AUC 0.94444, with approval as the positive class.')
p('The React frontend communicates with FastAPI to provide predictions, exact reference-based feature contributions, manual what-if analysis, income-grid decision exploration, and six-model comparisons. Annual USD and INR lakh inputs share a single conversion boundary using pinned purchasing-power-parity metadata. A Docker deployment serves the frontend and backend from one HTTPS origin on Render’s free compute plan.')
p('The system illustrates reproducible inference and transparent model inspection. Its limitations include historical decision labels, limited sample size, selection on the same cross-validation predictions, previously inspected test data, and unestablished probability calibration or fairness. It is intended for academic demonstration and does not determine real lending eligibility.')
p('Keywords: credit-card approval, supervised classification, CatBoost, balanced accuracy, threshold selection, FastAPI, React.')

page('Table of Contents')
tocp=p('')
begin=OxmlElement('w:fldChar');begin.set(qn('w:fldCharType'),'begin')
instr=OxmlElement('w:instrText');instr.set(qn('xml:space'),'preserve');instr.text=' TOC \\o "1-1" \\h \\z \\u '
separate=OxmlElement('w:fldChar');separate.set(qn('w:fldCharType'),'separate')
end=OxmlElement('w:fldChar');end.set(qn('w:fldCharType'),'end')
for el in [begin,instr,separate,end]:tocp.add_run()._r.append(el)

page('List of Figures and Tables')
list_anchor=len(doc.paragraphs)
list_p=p('')

page('1. Introduction, Problem Statement and Objectives')
sub('1.1 Introduction','Credit-card approval is a classification problem when a historical application is paired with its recorded decision. CreditLens studies this mapping and makes the fitted model observable through an interactive application. It estimates the approval-class score associated with a set of recorded inputs; it does not estimate repayment default, loss given default, or the economic suitability of granting credit.')
sub('1.2 Problem Statement','A prediction interface can be misleading if it hides feature units, confuses accuracy with individual probability, or applies an arbitrary cutoff. The project addresses these problems by preserving a fitted preprocessing pipeline, exposing its selected threshold, and showing how hypothetical changes alter the model output. The implementation must produce the same result in the browser and in direct Python inference.')
sub('1.3 Objectives','The objectives are to compare six implemented classifiers under a common validation procedure, prevent preprocessing and outcome leakage, select a final model using balanced accuracy, and preserve reproducible evidence. Software objectives include strict input validation, interpretable feature feedback, independent baseline and scenario states, purchasing-power input conversion, six-model agreement, and an application that runs without local services.')
p('Success is demonstrated through saved prediction audits, automated regression tests, a production frontend build, and actual hosted requests. Predictive usefulness is assessed using class-sensitive metrics rather than accuracy alone. Model associations are communicated with their limits throughout the interface.')

page('2. Literature Review and Existing System')
p('The AER CreditCard documentation identifies the target as whether a card application was accepted and specifies annual income in USD 10,000 units [1]. This makes the task one of learning historical approval behaviour. The documentation also records suspiciously low ages and a disagreement about the interpretation of dependents, both of which matter when preparing valid input data.')
p('Breiman’s Random Forests study explains prediction through ensembles of randomized trees [2]. Geurts, Ernst, and Wehenkel introduce additional split randomization in Extremely Randomized Trees [3]. These methods motivate comparisons between a single constrained tree and averaged ensembles. Their published general advantages do not establish which model must win on this particular dataset.')
p('Chen and Guestrin describe scalable regularized tree boosting in XGBoost [4]. Prokhorenkova et al. discuss prediction shift and ordered techniques in CatBoost [5]. CreditLens uses both libraries, but its common preprocessing converts the two categorical inputs to binary numeric columns. Therefore, native categorical target statistics are not the mechanism used by this saved CatBoost pipeline.')
sub('2.1 Existing System and Limitations','A manual rule sheet is simple to inspect but requires explicitly maintained cutoffs and may omit interactions. A basic classifier can capture patterns, yet a plain class label hides uncertainty, operating threshold, and model disagreement. The project’s local interfaces already addressed many of these concerns; this submission preserves their behaviour and extends the delivery to a hosted application. No measured performance claim is made for an unimplemented manual or commercial baseline.')

page('3. Proposed System and Requirements')
p('The proposed system separates browser state, HTTP validation, unit conversion, saved-pipeline inference, and presentation. A user submits a baseline applicant; subsequent scenario work refers to that submitted state. Model files load from paths resolved relative to the Python modules. Comparison artifacts are cached and checked against their saved feature order, class mapping, configuration, and cutoff.')
fig('architecture','Production system architecture: browser, API, saved pipelines and returned results.')
sub('3.1 Hardware and Software Requirements','The deployed configuration uses one Render free instance with 512 MB RAM and a single Uvicorn worker. This is a deployment allocation, not a measured minimum hardware requirement. A 64-bit development computer with sufficient memory for the full Python environment is suitable. Model inference uses CPU execution; no GPU, database, or persistent disk is required.')
p('The recorded environment uses Python 3.14.6, NumPy 2.5.4, pandas 3.1.0, scikit-learn 1.9.1, CatBoost 1.2.10 and XGBoost 3.4.1. React 19.3.1 and Vite 8.3.8 build the browser interface. Exact dependencies remain pinned to preserve serialization compatibility. FastAPI validates envelopes and exposes the existing application operations [6]–[9].')

page('4. Dataset Description and Feature Dictionary')
p('Each original observation is a historical credit-card application from AER CreditCard, attributed to Greene’s Table F21.4 [1]. The preserved experiment contains 1,055 training applications and 264 test applications. Approval is coded as yes = 1; rejection is no = 0. Split and source identifiers are audit metadata, never model predictors.')
table('Implemented input features and units',['Feature','Meaning and model representation'],[
    ['reports','Major derogatory credit-history reports; nonnegative count.'],
    ['age','Age in years, including fractions; values below 1 become missing.'],
    ['income','Annual income in USD 10,000 units inside the pipeline.'],
    ['dependents','Recorded nonnegative count; source offset disagreement retained.'],
    ['months','Months living at current address.'],
    ['majorcards','Observed 0/1 major-card code; exact count semantics unresolved.'],
    ['active','Number of active credit accounts.'],
    ['owner','Home ownership, exact yes/no categories.'],
    ['selfemp','Self-employment, exact yes/no categories.']])
p('Expenditure and share are not used: their relationship to spending after acceptance can introduce outcome information. The application does not infer missing semantic details such as gross versus net income, household versus individual income, or inflation adjustment. The original-only extract is redistributed with AER attribution and license information. Synthetic records do not enter this experiment.')

page('5. Exploratory Data Analysis')
p('Exploratory analysis uses original applications, with numerical correlations computed on the training partition. Training labels contain 818 approvals and 237 rejections; the test partition contains 205 approvals and 59 rejections. This imbalance motivates reporting recall for both classes.')
fig('class_distribution','Recorded class distribution of the original training and test partitions.',4.8)
fig('correlation','Training-only Pearson feature correlations; ages below one are treated as missing.',4.4)
p('Correlation summarizes pairwise linear association, not causality or tree interaction strength. No correlation ranking was used to tune the preserved model. A high approval share makes an always-approve rule appear accurate while its balanced accuracy remains 0.5.')

page('6. Cleaning, Feature Engineering and Leakage Prevention')
p('The fixed cleaning rule marks age below one as missing. Five training ages trigger this rule. The numerical pipeline learns per-feature medians within each fitting fold, imputes missing values, then applies StandardScaler. For numerical value x, the transformed value is z = (x − μtrain) / σtrain after imputation. These statistics are never estimated from a validation fold or test partition.')
fig('preprocessing','Input validation and preprocessing flow; fitted statistics stay inside the saved pipeline.')
p('OneHotEncoder uses drop=if_binary, handle_unknown=error and dense output for owner and selfemp. The resulting yes indicators preserve the fitted category ordering. A common preprocessor allows all six model families to consume the same information. Scaling particularly helps the regularized linear model; trees are largely insensitive to monotone linear rescaling.')
p('Feature engineering is deliberately limited to age cleaning, numerical imputation and standardization, binary encoding, and explicit income-unit conversion. There are no unimplemented debt-to-income ratios, credit scores, oversampling stages, or inferred demographic features. The pipeline excludes spending variables and identifiers. Original source identifiers are disjoint across training and test partitions; no unverified synthetic lineage is assumed. These controls follow the pipeline-based leakage precautions in scikit-learn documentation [6].')

page('7. Machine Learning and Experimental Methodology')
p('The recorded split is preserved rather than regenerated during documentation. Five stratified folds use shuffle=True and random_state=42. Every candidate is fitted on four training folds and predicts the remaining fold, producing one out-of-fold probability for each of the 1,055 training applications. Preprocessing is cloned and fitted separately for every training fold.')
fig('workflow','Recorded training workflow: cross-validation selection, final refit and saved test evaluation.')
p('The experiment evaluates ten candidate configurations across six model families: one each for Logistic Regression, Decision Tree, Random Forest and Extra Trees, and three each for XGBoost and CatBoost. Each candidate’s threshold maximizes balanced accuracy on its pooled OOF probabilities. Within each family, configurations are ranked by balanced accuracy and then ROC-AUC. The same ranking selects the final family; declared model order resolves any remaining tie.')
p('The selected pipeline is refitted on all 1,055 original training applications. Its fixed threshold is then applied to the 264 original test applications. This is not nested cross-validation: configuration and threshold selection reuse the OOF outcomes, so selected validation scores may be optimistic. The test applications were inspected during earlier project work; they are a preserved benchmark, not a newly collected external assessment. This report recomputes metrics from saved outputs without training a new model.')

page('8. Logistic Regression and Decision Tree')
sub('8.1 Logistic Regression','Logistic Regression models p(y=1|x) = 1 / (1 + exp(−(β0 + βᵀx))). Its coefficients define an additive boundary in transformed feature space. Fitting minimizes binary log loss plus the estimator’s regularization term. For n observations, log loss is −(1/n) Σ[yi log(pi) + (1−yi) log(1−pi)]. L2 regularization discourages excessively large coefficients; C controls inverse regularization strength.')
p('The saved configuration uses max_iter=2000, C=1 and seed 42, with the recorded estimator defaults preserved. Numerical standardization places heterogeneous features on comparable scales. A coefficient describes a conditional change in log odds in this fitted model, not an intervention effect. The selected OOF threshold is 0.7564612667969042. Its OOF accuracy is 0.79147 and balanced accuracy is 0.75464. It has the highest accuracy among the six selected configurations but does not win the balanced-accuracy criterion.')
sub('8.2 Decision Tree','A classification tree partitions feature space through successive conditions. A node with class proportions pk has Gini impurity G = 1 − Σ pk². A split is chosen to reduce the sample-weighted impurity of its child nodes. A leaf predicts a class proportion, producing piecewise-constant probability estimates. The saved tree uses max_depth=5 and min_samples_leaf=30, which limit complexity and avoid very small leaves.')
p('The selected tree cutoff is 0.8529411764705882, with OOF balanced accuracy 0.73906. Its rules are easy to visualize, but a single fitted tree can be sensitive to data changes. A leaf fraction is an empirical estimate and may be poorly calibrated, especially when few representative applications occupy a region.')

page('9. Random Forest and Extra Trees')
sub('9.1 Random Forest','Random Forest averages probability estimates from many randomized classification trees: p̂(x) = (1/B) Σb p̂b(x). Random row sampling and feature subsampling reduce dependence among trees, so averaging can reduce variance relative to one tree [2]. The implementation uses 250 estimators, max_depth=8, min_samples_leaf=10, n_jobs=4 and random_state=42. Remaining parameters follow the saved estimator settings.')
p('The recorded forest threshold is 0.8029109750586925. Its OOF balanced accuracy is 0.74681 and ROC-AUC is 0.81746. The threshold converts an ensemble score to a label; the fraction of available models agreeing with that label in the application is a different quantity. The comparison pipeline is a previously rebuilt artifact, with provenance stored alongside it. Its tiny OOF rounding differences are explicitly recorded.')
sub('9.2 Extra Trees','Extra Trees introduces stronger randomization in candidate split thresholds. In the scikit-learn configuration used here, the default bootstrap=False means trees use the training sample without bootstrap resampling. Averaging still reduces variability, while randomized thresholds can alter the bias–variance trade-off [3]. The project uses the same 250-tree, depth-8 and minimum-leaf-10 limits as the forest.')
p('The historical Extra Trees OOF threshold is 0.7744681536587785 and balanced accuracy is 0.73528. Its previously rebuilt comparison artifact stores 0.7744681536587786. The difference is approximately one floating-point unit and is disclosed rather than silently rounded away. The application uses each loaded artifact’s own full-precision cutoff, whereas the report’s historical comparison charts use recorded OOF thresholds. Neither ensemble is selected as the primary model.')

page('10. XGBoost: Regularized Gradient Boosting')
p('XGBoost constructs an additive score Fm(x) = Fm−1(x) + η fm(x), where each new tree attempts to improve the current objective. For binary classification, a logistic transformation maps the margin to an approval-class probability. Unlike bagging, boosting builds trees sequentially; a later tree responds to residual gradient information from the existing ensemble [4].')
p('The regularized objective can be written L = Σi l(yi, F(xi)) + Σm Ω(fm), with Ω(f) = γT + (λ/2) Σj wj² for a tree with T leaves and leaf weights wj. A second-order expansion uses the first and second derivatives of the loss to evaluate split improvements. The project uses histogram tree construction, which groups continuous values into bins to make split search efficient.')
sub('10.1 Implemented Search','Three candidates use (n_estimators, max_depth, learning_rate) equal to (150, 2, 0.05), (200, 3, 0.05), and (200, 4, 0.03). All use min_child_weight=10, subsample=0.85, colsample_bytree=0.9, reg_lambda=5, tree_method=hist, n_jobs=4, seed 42 and logloss evaluation. Candidate selection follows the same OOF balanced-accuracy objective as the other families.')
p('Learning rate controls the contribution of each added tree. Depth limits interaction complexity, minimum child weight constrains supported splits, and row/column subsampling adds regularization. The selected XGBoost validation score has balanced accuracy 0.75257 and ROC-AUC 0.82547 at threshold 0.778205931186676. Its ROC-AUC is the highest selected OOF AUC, but the declared model selection objective gives priority to balanced accuracy at the selected operating point.')

page('11. CatBoost and Its Mathematical Foundations')
p('CatBoost is a gradient-boosted decision-tree library whose published methods address prediction shift and categorical-feature processing [5]. The project’s common preprocessor supplies numerical columns, including encoded owner and selfemp indicators. The saved implementation therefore does not pass raw categories through CatBoost’s native categorical-statistics interface. Algorithmic capabilities described in the literature must be distinguished from options actually used in this experiment.')
p('For binary classification, a tree ensemble produces a margin F(x); p(x) = 1/(1+exp(−F(x))). Binary log loss measures disagreement between p and the observed label. Boosting updates the ensemble to improve that loss while regularization and limited depth control complexity. The project examines 150 iterations at depth 3, 200 at depth 4, and 200 at depth 5, all with learning_rate=0.05, l2_leaf_reg=5, random_seed=42 and thread_count=4.')
p('The selected model is the second candidate: 200 iterations and configured depth 4. The saved threshold is 0.8195131625146552. Its OOF balanced accuracy is 0.75994, slightly above the nearest selected alternative. The modest validation margin does not establish statistical superiority; repeated or nested validation would be needed to assess selection stability.')
fig('importance','Saved CatBoost feature importance, using PredictionValuesChange across transformed features.',5.35)
p('Importance summarizes the fitted ensemble and is not a causal ranking. It does not replace the per-applicant reference-based contributions shown in the interface.')

page('12. Hyperparameters and Their Significance')
table('Configured model families and search controls',['Model','Recorded controls'],[
    ['Logistic Regression','max_iter=2000; C=1; seed 42'],
    ['Decision Tree','max_depth=5; min_samples_leaf=30; seed 42'],
    ['Random Forest','250 trees; depth 8; leaf minimum 10; n_jobs=4'],
    ['Extra Trees','250 trees; depth 8; leaf minimum 10; n_jobs=4'],
    ['XGBoost','150/200 trees; depth 2/3/4; rate 0.05/0.03; λ=5'],
    ['CatBoost','150/200 iterations; depth 3/4/5; rate 0.05; L2=5']])
p('The search contains deliberately small, declared candidate sets rather than an exhaustive optimizer. Depth is a configured maximum or structural control, not proof that every fitted tree reaches that depth. The number of trees controls ensemble capacity and inference work. Minimum leaf size and minimum child weight reduce reliance on sparsely supported partitions. L2 penalties regularize coefficient or leaf-weight magnitude.')
p('The random seed supports repeatability for a fixed implementation, while parallel tree accumulation can still vary in the last floating-point digits. Each artifact retains its full settings and library versions. The report uses the saved parameters rather than inventing a larger search. A hyperparameter is selected before final fitting; the decision threshold is selected from OOF scores and then stored separately from the estimator.')
p('There is no class-weight search, SMOTE step, feature-selection optimizer, calibration layer, or early-stopping validation set in the recorded training routine. Adding any of those would create a new experiment requiring new evidence and an independent evaluation protocol.')

page('13. Evaluation Metrics and Their Formulas')
p('Approval is the positive class. TP counts approved applications predicted approved, TN counts rejected applications predicted rejected, FP counts rejected applications predicted approved, and FN counts approved applications predicted rejected. Confusion matrices in this report place actual classes in rows and predictions in columns, in [Rejected, Approved] order.')
table('Metrics and interpretation',['Metric','Formula and meaning'],[
    ['Accuracy','(TP + TN) / N; fraction of all labels predicted correctly.'],
    ['Precision','TP / (TP + FP); approval fraction among predicted approvals.'],
    ['Recall / TPR','TP / (TP + FN); fraction of recorded approvals recovered.'],
    ['Specificity / TNR','TN / (TN + FP); fraction of recorded rejections recovered.'],
    ['Balanced accuracy','(TPR + TNR) / 2; gives both classes equal weight.'],
    ['F1-score','2TP / (2TP + FP + FN); harmonic mean of precision and recall.'],
    ['ROC-AUC','Area under TPR versus FPR as the score threshold varies.']])
p('For the saved test matrix, TP=159, TN=54, FP=5 and FN=46. Thus precision is 159/164 = 0.96951, approval recall is 159/205 = 0.77561, and rejection recall is 54/59 = 0.91525. Their average is 0.84543. Accuracy is 213/264 = 0.80682. These measures describe the evaluated population; a score of 0.93 for one applicant does not mean the system is 93% accurate for that person.')
p('ROC-AUC measures ranking across thresholds and can favour a different candidate from balanced accuracy at one operating point. Neither metric establishes calibrated probabilities, fairness, repayment performance, or causal explanations. Threshold-dependent metrics must always be associated with the cutoff used to compute them [6].')

page('14. Model Performance Comparison')
p('Figures 7 and 8 compare selected configurations on the same saved OOF applications. They do not mix validation results for five models with test results for the winner. Every displayed accuracy and balanced accuracy was recomputed and matched against the saved metadata.')
fig('accuracy','Accuracy comparison from selected training OOF predictions (n=1,055).',4.5)
fig('balanced_accuracy','Balanced-accuracy comparison from selected training OOF predictions (n=1,055).',4.5)
table('Selected OOF validation results',['Model','Accuracy','Balanced accuracy','ROC-AUC'],[
    [r['model'],f"{r['accuracy']:.4f}",f"{r['balanced_accuracy']:.4f}",f"{r['roc_auc']:.4f}"] for r in E['validation']])
p('Logistic Regression leads OOF accuracy; CatBoost leads the declared balanced-accuracy objective by a modest margin.')

page('15. Precision, Recall, F1 and Confusion Matrices')
fig('precision_recall_f1','OOF precision, approval recall and F1-score using each recorded threshold.',5.65)
fig('confusion_oof','Selected-model OOF confusion matrices; rows actual and columns predicted.',5.65)
p('The OOF panels use 237 rejected and 818 approved training applications. A high precision can accompany missed approvals when the threshold is conservative. These are selection-conditioned validation summaries, not confidence intervals or independently replicated estimates. Full numerical results are retained in documentation/validation-metrics.csv.')

page('16. ROC-AUC and Final Model Selection')
fig('roc','ROC curves from saved training OOF scores and the separate saved CatBoost test scores.',5.8)
p('The winner is selected by OOF balanced accuracy, with ROC-AUC used only to break a tie. CatBoost reaches 0.75994 OOF balanced accuracy; Logistic Regression reaches 0.75464 and XGBoost 0.75257. XGBoost’s OOF AUC of 0.82547 exceeds CatBoost’s 0.81808, which demonstrates why the selection objective must be specified before interpreting rankings.')
fig('confusion_test','Preserved CatBoost final test confusion matrix (264 original applications).',3.15)
p('CatBoost’s saved test ROC-AUC is 0.94444, compared with 0.81808 on selected OOF predictions. A more favourable test result can arise from partition variation. The difference must not be presented as proof that deployment or refitting improved generalization. The test benchmark had been examined previously, and no additional test-set tuning was performed for this submission.')

page('17. Decision Threshold Optimization')
p('For candidate probabilities p, the training routine evaluates finite ROC thresholds and maximizes BA(t) = [TPR(t) + 1 − FPR(t)] / 2. Among equal scores it prefers a cutoff closest to 0.5, then the lower cutoff. A prediction is approved exactly when p ≥ t. This rule uses full floating-point values, even when the UI displays rounded percentages.')
fig('threshold','CatBoost OOF threshold analysis; the chosen cutoff uses training predictions only.',5.65)
p('The selected t=0.8195131625146552 is much higher than the conventional 0.5. It reflects the score distribution and balanced-accuracy objective in this experiment; it is not a minimum bank approval probability or a validated business-risk policy. A deployed institution would need an explicitly justified cost function and current representative outcomes before setting an operational threshold.')
p('The same OOF predictions are used for configuration and threshold choice, so an independent validation layer would strengthen future estimates. Tests check equality at the exact cutoff and rejection immediately below it. The income-search feature does not re-optimize this threshold: it holds the saved cutoff fixed while evaluating hypothetical inputs on a finite grid.')

page('18. Frontend and Backend Implementation')
sub('18.1 React Frontend','The interface groups applicant profile, credit record, and household/residence inputs. Reducer-based state separates editable drafts from the submitted baseline and scenario results. Request identifiers and abort handling prevent a late response from replacing a newer analysis. Selecting a tested income changes only the scenario, while a new successful applicant submission resets the exploration context. Keyboard-accessible selectors accompany the income graph.')
sub('18.2 FastAPI Backend','GET /api/model publishes artifact-derived facts and the example applicant. POST /api/analyse returns the prediction and explanation; /api/what-if compares changed inputs; /api/income-search evaluates a bounded grid; /api/compare-models scores the same canonical applicant with six saved pipelines. Numerical strings, booleans, invalid categorical values, extra fields and unsupported encodings receive validation errors. Unknown numerical values use the saved training medians.')
sub('18.3 Explanations and Currency Conversion','The explanation code evaluates all 2⁹ feature coalitions relative to one saved reference applicant and computes exact Shapley contributions to approval probability. The reference uses training medians and owner=no, selfemp=no. Reference probability plus contributions equals the applicant probability; this is an association relative to that reference, not a causal explanation.')
p('USD input is divided by 10,000 once. INR lakh input is multiplied by 100,000, divided by the pinned PPP factor 19.8389160640447 INR per international dollar (year 2025), then divided by 10,000. This converts purchasing power, not market foreign exchange. The original factor and source snapshot are preserved [10].')

page('19. Application Screenshots and Working Examples')
p('The following screenshots were captured from the actual Render deployment. The example uses reports=0, age=30.75, annual income USD 23,150, dependents=1, months=17, majorcards=1, active=8, owner=no and selfemp=no. Its CatBoost approval-class score is 0.9318384078292717, producing Approved at the preserved threshold.')
fig('deployed_prediction','Actual deployed applicant prediction and reference-based explanation.',5.85)
doc.add_page_break()
doc.add_heading('19.1 Deployed Decision Exploration',2)
fig('deployed_graph','Actual deployed graph of evaluated incomes with the selected decision flip.',5.6)
fig('deployed_studio','Actual deployed selected-scenario six-model comparison.',5.6)
p('A USD 2,100–135,000 grid with step 1,000 includes the exact off-grid baseline and scores 134 points. The nearest tested rejection is USD 14,100, score 0.7687653092066488. Four of six models predict Approved for that scenario, while active CatBoost predicts Rejected. Agreement is not approval confidence.')

page('20. Testing, Validation and Deployment')
p('All 39 existing Python tests, two added production-origin tests, and 16 frontend tests pass. Coverage includes actual saved-model inference, explanation additivity, strict API validation, missing numerical inputs, independent scenarios, income units, grid limits, exact threshold boundaries, unavailable comparison models and stale-response guards. Streamlit workflow tests also pass. The Vite production build and Python dependency check succeed. Saved model hashes are checked to verify that deployment and documentation do not modify fitted artifacts.')
table('Verification scope and evidence',['Area','Verification'],[
    ['Python','41 unittest cases; saved model, API and production-origin checks.'],
    ['Frontend','16 Node tests; Vite production bundle succeeds.'],
    ['Hosted API','Health, metadata, prediction, what-if, search and six-model comparison.'],
    ['Input handling','Invalid payloads rejected; USD/INR conversion checked.'],
    ['Browser','Actual prediction, graph selection and model agreement; screenshots.'],
    ['Artifacts','Model hashes preserved; report metrics match saved evidence.']])
sub('20.1 Deployment Methodology','A multi-stage Docker build compiles React with Node 24, then copies the static output into a Python 3.14 runtime. FastAPI mounts the built website after registering API routes. Uvicorn listens on Render’s PORT variable using one worker. The production browser calls same-origin /api URLs; configured exact origins remain available for separate frontends. The service uses Render’s explicitly selected $0 free compute plan in Singapore [11].')
p('Free hosting can sleep after inactivity and delay the first request. No paid service, persistent disk or database is provisioned. The public demo works independently of local processes. The application does not store submitted applicants, although the hosting infrastructure necessarily processes network requests. Availability and load testing over long periods remain outside this submission’s measured scope.')

page('21. Results, Limitations, Future Scope and Conclusion')
sub('21.1 Results and Discussion','The preserved CatBoost test outputs contain 54 correctly rejected applications, five false approvals, 46 false rejections and 159 correctly approved applications. Test precision is 96.95%, recall 77.56%, F1 86.18%, accuracy 80.68% and balanced accuracy 84.54%. These results are consistent with the saved artifact and the hosted application. The report’s visual comparisons and numerical tables are derived from recorded probabilities, not fabricated charts or re-estimated models.')
sub('21.2 Limitations and Future Scope','Historical approval decisions can encode policy and social biases; the label is not repayment performance. The experiment is limited in size, time period and population. Source ambiguity remains for dependents and majorcards. No external, temporal, fairness, calibration, confidence-interval or adversarial robustness study has been completed. Scenario combinations can fall outside representative training inputs, and reference-based contributions are not causal effects.')
p('Future work should collect current representative applications with appropriate permissions, reserve an untouched temporal or external test set, use nested validation for configuration and threshold selection, assess calibration, and measure relevant subgroup errors. User research and assistive-technology audits could improve interface accessibility. Any operational lending use would require a separate validated decision process and human accountability.')
sub('21.3 Conclusion and Project Links','CreditLens demonstrates a complete path from an auditable classification experiment to a working explanatory web application. Its contribution is the consistent use of fitted preprocessing, saved full-precision thresholds, explicit feature units, and reproducible outputs across Python and the hosted interface.')
p('GitHub repository: https://github.com/LakshKhatri/CreditLens-ML')
p('Live application: https://creditlens-ml-q08s.onrender.com')

page('22. References')
refs=[
    '[1] C. Kleiber and A. Zeileis, “CreditCard: Expenditure and Default Data,” AER documentation. [Online]. Available: https://search.r-project.org/CRAN/refmans/AER/html/CreditCard.html. Accessed: Dec. 8, 2026.',
    '[2] L. Breiman, “Random Forests,” Machine Learning, vol. 45, pp. 5–32, 2001, doi: 10.1023/A:1010933404324.',
    '[3] P. Geurts, D. Ernst, and L. Wehenkel, “Extremely randomized trees,” Machine Learning, vol. 63, pp. 3–42, 2006, doi: 10.1007/s10994-006-6226-1.',
    '[4] T. Chen and C. Guestrin, “XGBoost: A Scalable Tree Boosting System,” Proc. ACM SIGKDD, pp. 785–794, 2016, doi: 10.1145/2939672.2939785.',
    '[5] L. Prokhorenkova et al., “CatBoost: unbiased boosting with categorical features,” Advances in Neural Information Processing Systems, vol. 31, 2018. [Online]. Available: https://arxiv.org/abs/1706.09516.',
    '[6] Scikit-learn developers, “Common pitfalls and recommended practices” and “Model evaluation.” [Online]. Available: https://scikit-learn.org/stable/common_pitfalls.html and https://scikit-learn.org/stable/modules/model_evaluation.html. Accessed: Dec. 8, 2026.',
    '[7] FastAPI, “Static Files.” [Online]. Available: https://fastapi.tiangolo.com/tutorial/static-files/. Accessed: Dec. 8, 2026.',
    '[8] React, “Managing State.” [Online]. Available: https://react.dev/learn/managing-state. Accessed: Dec. 8, 2026.',
    '[9] Vite, “Building for Production.” [Online]. Available: https://vite.dev/guide/build. Accessed: Dec. 8, 2026.',
    '[10] World Bank, “PPP conversion factor, households and NPISHs final consumption expenditure,” indicator PA.NUS.PRVT.PP. [Online]. Available: https://data.worldbank.org/indicator/PA.NUS.PRVT.PP?locations=IN. Project snapshot retrieved Nov. 27, 2026.',
    '[11] Render, “Deploy for Free” and “Docker on Render.” [Online]. Available: https://render.com/docs/free and https://render.com/docs/docker. Accessed: Dec. 8, 2026.'
]
for ref in refs:
    par=p(ref);par.paragraph_format.line_spacing=1.5;par.paragraph_format.space_after=Pt(7)

list_p.text='\n'.join([f'Figure {i}. {c}' for i,c in enumerate(figures,1)])+'\n\n'+'\n'.join([f'Table {i}. {c}' for i,c in enumerate(tables,1)])
list_p.paragraph_format.line_spacing=1.5
list_p.alignment=WD_ALIGN_PARAGRAPH.LEFT
for r in list_p.runs:r.font.size=Pt(12)
doc.core_properties.title='CreditLens – Credit Card Approval Prediction Using Machine Learning'
doc.core_properties.author='Laksh Khatri; Harshvardhan Singh; Abhiraj Singh'
doc.core_properties.subject='Academic project report with preserved experimental evidence'
path=OUT/'CreditLens_Final_Report.docx'
doc.save(path)
print(path)
print(f'{len(figures)} figures, {len(tables)} tables; {sum(len(p.text.split()) for p in doc.paragraphs)} paragraph words')
