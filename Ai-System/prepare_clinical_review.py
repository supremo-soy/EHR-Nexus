"""Create a blocked review packet; never approves or activates a clinical model."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from clinical_core import ENGINE_VERSION
from clinical_core.governance import software_identity,medication_coverage


def packet():
    return {'schemaVersion':1,'engineVersion':ENGINE_VERSION,'status':'blocked-missing-qualified-review',
        'softwareIdentity':software_identity(),'clinicalReviewer':None,'clinicalApproval':None,
        'probabilityClaimsAllowed':False,'automatedPrescribingAllowed':False,
        'datasetRequirements':{'lawfulUseReviewedBy':None,'deidentificationReviewedBy':None,
            'outcomeReviewer':None,'provenanceReviewedBy':None,'sampleSizeRationale':None,
            'trainingPatientIds':None,'trainingSiteIds':None,'trainingEndDate':None,
            'tuningPatientIds':None,'tuningSiteIds':None,'tuningEndDate':None,
            'note':'Use deidentified partition keys; include all training and tuning sources. Never put patient notes into this packet.'},
        'clinicalScope':{'targetPopulation':None,'includedConditions':[],'excludedPopulations':[],
            'minimumAge':None,'maximumAge':None,'allowedSexAtBirth':[],'pregnancyAllowed':False,
            'unsupportedInputs':[],'escalationBoundaries':None,'acceptableErrorHarms':None},
        'requiredCaseTypes':['in-scope','missing-input','out-of-scope','negation','verified-laboratory'],
        'acceptanceCriteria':{'approvedBy':None,'approverRole':None,'approvedAt':None,'criteria':[],
            'note':'Clinical/statistical reviewers must specify per-condition support, precision, recall and subgroup thresholds before evaluation.'},
        'referenceReview':{'checkedAt':'2026-10-16','clinicalReview':None,
            'news2':'https://www.rcp.ac.uk/media/a4ibkkbf/news2-final-report_0_0.pdf',
            'currentLipidGuideline':'https://www.ahajournals.org/doi/10.1161/CIR.0000000000001423',
            'pceStatus':'Historical reference only; PREVENT-ASCVD is not implemented.'},
        'medicationCoverage':medication_coverage(),
        'feedbackPolicy':'Review and curate separately. No feedback automatically enters evaluation, training or a release.',
        'requiredEvidence':['Independent dataset and outcome review','Exact complete-pipeline report schema 3',
            'Local/remote parity on the same deidentified dataset','Qualified calculator and medication reference-case review',
            'Hash-bound named release decision','Monitoring owner and rollback plan'],
        'monitoringOwner':None,'rollbackPlan':None,
        'limitation':'This unsigned packet records missing evidence; software cannot verify reviewer qualifications or lawful use.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
    with args.output.open('x',encoding='utf-8') as stream:json.dump(packet(),stream,indent=2)
    print('Blocked clinical review packet created; no approval or runtime state changed.')
