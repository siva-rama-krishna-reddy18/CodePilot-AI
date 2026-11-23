from pydantic import BaseModel


class RelevantFile(BaseModel):
    path: str
    reason: str
    language: str | None = None


class CodeSnippet(BaseModel):
    file_path: str
    start_line: int
    end_line: int
    content: str
    retrieval_method: str


class RepositoryContext(BaseModel):
    languages: list[str] = []
    frameworks: list[str] = []
    file_count: int = 0
    relevant_files: list[RelevantFile] = []
    code_snippets: list[CodeSnippet] = []
    testing_conventions: str | None = None
    summary: str = ""


class IssueAnalysis(BaseModel):
    problem_summary: str
    expected_behavior: str
    acceptance_criteria: list[str]
    affected_modules: list[str]
    ambiguities: list[str]
    missing_information: list[str]


class ImplementationStep(BaseModel):
    step_number: int
    description: str
    file_path: str | None = None
    change_type: str


class ImplementationPlan(BaseModel):
    problem_summary: str
    root_cause_hypothesis: str = ""
    relevant_files: list[RelevantFile] = []
    implementation_steps: list[ImplementationStep] = []
    acceptance_criteria: list[str] = []
    test_strategy: str = ""
    potential_risks: list[str] = []
    dependencies: list[str] = []


class FileChange(BaseModel):
    file_path: str
    change_type: str
    description: str


class CodeGenerationResult(BaseModel):
    patch: str = ""
    changed_files: list[FileChange] = []
    change_summary: str = ""
    risks: list[str] = []


class TestResult(BaseModel):
    passed: int
    failed: int
    errors: int
    test_output: str
    duration_ms: int
    failures: list[str]


class ReviewFinding(BaseModel):
    severity: str
    category: str
    description: str
    file_path: str | None = None
    line_number: int | None = None


class ReviewResult(BaseModel):
    summary: str = ""
    findings: list[ReviewFinding] = []
    satisfies_requirements: bool = False
    test_coverage_adequate: bool = False
    approval_recommendation: str = ""
    risk_assessment: str = ""
