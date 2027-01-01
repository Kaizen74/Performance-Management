import { useState, useCallback } from 'react';
import { TemplateLinks } from './TemplateLinks';
import { api } from '../lib/api';
import { useAnalysis } from '../contexts/AnalysisContext';

interface UploadedEmployee {
  documentId: string;
  employeeName: string;
  jobTitle?: string;
  department?: string;
  seniorityLevel?: string;
  goalCount: number;
}

export interface GoalsTableResponse {
  success: boolean;
  fileName: string;
  employeeCount: number;
  totalGoals: number;
  columnMapping: Record<string, string>;
  employees: UploadedEmployee[];
  /** True when earlier decisions were put into a saved check first */
  previousSaved: boolean;
  /** What the app had to work out about whose goals are whose */
  notes: string[];
}

export function GoalsTableUploader() {
  const {
    goalDocuments,
    setGoalDocuments,
    setCurrentStep,
    needReader,
    requestRun,
  } = useAnalysis();

  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<GoalsTableResponse | null>(null);

  const handleDrop = useCallback(
    async (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const files = Array.from(e.dataTransfer.files);
      if (files.length > 0) {
        await processFile(files[0]);
      }
    },
    []
  );

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      await processFile(e.target.files[0]);
    }
  };

  const processFile = async (file: File) => {
    const allowedExtensions = ['.csv', '.xlsx', '.xls'];
    const fileExt = file.name.toLowerCase().substring(file.name.lastIndexOf('.'));

    if (!allowedExtensions.includes(fileExt)) {
      setUploadError(`Unsupported file type: ${fileExt}. Please upload CSV or Excel (.xlsx, .xls) files.`);
      return;
    }

    setUploading(true);
    setUploadError(null);
    setUploadResult(null);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const result = await api<GoalsTableResponse>('/upload/goals-table', { method: 'POST', form: formData });
      setUploadResult(result);

      setGoalDocuments(
        result.employees.map((emp) => ({
          documentId: emp.documentId,
          fileName: `${emp.employeeName || 'Unknown'} (${file.name})`,
          documentType: 'goals' as const,
        }))
      );

    } catch (error) {
      setUploadError(error instanceof Error ? error.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleClearAll = () => {
    setGoalDocuments([]);
    setUploadResult(null);
    setUploadError(null);
  };

  const handleNext = () => {
    if (needReader()) return;
    requestRun(true);
    setCurrentStep('processing');
  };

  const handleBack = () => {
    setCurrentStep('uploadStrategy');
  };

  return (
    <div className="max-w-3xl mx-auto">
      <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-6">
        <h2 className="text-xl font-semibold text-slate-900 mb-2">
          Upload Employee Goals Table
        </h2>
        <p className="text-slate-500 mb-6">
          Upload the completed template, or a CSV or Excel export from your HR system
          (e.g., Workday, SAP SuccessFactors).
        </p>

        {/* Upload Error */}
        {uploadError && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm">
            {uploadError}
          </div>
        )}

        {!uploadResult && goalDocuments.length > 0 && (
          <p className="mb-6 text-sm text-slate-900 bg-brand-subtle border border-brand-primary rounded-lg px-4 py-3">
            The goals of {goalDocuments.length} {goalDocuments.length === 1 ? 'person' : 'people'} are already here.
            Choose Start Analysis to use them again, or upload a new file to replace them.
          </p>
        )}

        {!uploadResult && <TemplateLinks kind="goals" />}

        {/* Drop Zone - only show if no file uploaded yet */}
        {!uploadResult && (
          <div
            onDrop={handleDrop}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            data-testid="goals-table-upload"
            className={`
              border-2 border-dashed rounded-lg p-8 text-center transition-colors
              ${dragOver
                ? 'border-blue-500 bg-blue-50'
                : 'border-slate-300 hover:border-slate-400'
              }
              ${uploading ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
            `}
          >
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              onChange={handleFileSelect}
              className="hidden"
              id="goals-table-upload-input"
              disabled={uploading}
            />
            <label
              htmlFor="goals-table-upload-input"
              className="cursor-pointer"
            >
              <TableIcon className="w-12 h-12 text-slate-400 mx-auto mb-4" />
              <p className="text-slate-600 font-medium">
                {uploading ? 'Processing file...' : 'Drop goals table here or click to upload'}
              </p>
              <p className="text-sm text-slate-400 mt-1">
                CSV, Excel (.xlsx, .xls) - Exported from HR systems
              </p>
              <p className="text-xs text-slate-400 mt-2">
                Expected columns: Employee Name, Goals, Job Title (optional), Department (optional)
              </p>
            </label>
          </div>
        )}

        {/* Upload Result Summary */}
        {uploadResult && (
          <div className="mt-4 space-y-4">
            <div className="p-4 bg-green-50 border border-green-200 rounded-lg">
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center space-x-2">
                  <CheckIcon className="w-5 h-5 text-green-600" />
                  <span className="font-medium text-green-800">
                    Successfully processed {uploadResult.fileName}
                  </span>
                </div>
                <button
                  onClick={handleClearAll}
                  className="text-sm text-red-600 hover:text-red-800"
                >
                  Clear & Upload Different File
                </button>
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm text-green-700">
                <div>
                  <span className="font-medium">{uploadResult.employeeCount}</span> employees
                </div>
                <div>
                  <span className="font-medium">{uploadResult.totalGoals}</span> total goals
                </div>
              </div>
            </div>

            {uploadResult.notes.length > 0 && (
              <ul className="text-sm text-slate-800 bg-amber-50 border border-amber-300 rounded-lg px-4 py-3 space-y-1" data-testid="upload-notes">
                {uploadResult.notes.map((note) => <li key={note}><span aria-hidden="true">⚠ </span>{note}</li>)}
              </ul>
            )}

            {uploadResult.previousSaved && (
              <p className="text-sm text-slate-800 bg-slate-50 border border-slate-200 rounded-lg px-4 py-3">
                The decisions recorded on the previous goals were saved first. You will find them under Quarterly Check.
              </p>
            )}

            {/* Column Mapping Info */}
            <div className="p-3 bg-slate-50 rounded-lg text-sm">
              <p className="font-medium text-slate-700 mb-2">Detected Columns:</p>
              <div className="flex flex-wrap gap-2">
                {Object.entries(uploadResult.columnMapping).map(([key, column]) => (
                  <span key={key} className="px-2 py-1 bg-white rounded border border-slate-200 text-slate-600">
                    {key}: <span className="font-medium">{column}</span>
                  </span>
                ))}
              </div>
            </div>

            {/* Employee List */}
            <div>
              <h3 className="text-sm font-medium text-slate-700 mb-3">
                Employees to Analyze ({uploadResult.employees.length})
              </h3>
              <div className="max-h-64 overflow-y-auto border border-slate-200 rounded-lg">
                <table className="min-w-full divide-y divide-slate-200">
                  <thead className="bg-slate-50 sticky top-0">
                    <tr>
                      <th className="px-3 py-2 text-left text-xs font-medium text-slate-500 uppercase">Name</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-slate-500 uppercase">Job Title</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-slate-500 uppercase">Department</th>
                      <th className="px-3 py-2 text-center text-xs font-medium text-slate-500 uppercase">Goals</th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-slate-100">
                    {uploadResult.employees.map((emp) => (
                      <tr key={emp.documentId} className="hover:bg-slate-50">
                        <td className="px-3 py-2 text-sm text-slate-900">
                          {emp.employeeName || 'Unknown'}
                        </td>
                        <td className="px-3 py-2 text-sm text-slate-600">
                          {emp.jobTitle || '-'}
                        </td>
                        <td className="px-3 py-2 text-sm text-slate-600">
                          {emp.department || '-'}
                        </td>
                        <td className="px-3 py-2 text-sm text-slate-600 text-center">
                          <span className="px-2 py-0.5 bg-blue-100 text-blue-700 rounded-full text-xs font-medium">
                            {emp.goalCount}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Navigation */}
        <div className="flex items-center justify-between mt-6 pt-6 border-t border-slate-200">
          <button
            onClick={handleBack}
            className="px-4 py-2 text-slate-600 hover:text-slate-800 transition-colors"
          >
            Back
          </button>
          <button
            onClick={handleNext}
            disabled={goalDocuments.length === 0}
            className={`
              px-6 py-2 rounded-lg font-medium transition-colors
              ${goalDocuments.length > 0
                ? 'bg-blue-600 text-white hover:bg-blue-700'
                : 'bg-slate-100 text-slate-400 cursor-not-allowed'
              }
            `}
          >
            Start Analysis
          </button>
        </div>
      </div>

      {/* Help Text */}
      <div className="mt-4 p-4 bg-blue-50 rounded-lg border border-blue-100">
        <h4 className="font-medium text-blue-800 mb-2">Tips for Best Results</h4>
        <ul className="text-sm text-blue-700 space-y-1">
          <li>Ensure your file has a column with employee names</li>
          <li>Use one row per goal. Goals numbered 1, 2, 3 in one cell, or in columns named Goal 1, Goal 2, also work</li>
          <li>Include job title, department, and seniority level for richer analysis</li>
          <li>The system will automatically detect column mappings</li>
        </ul>
      </div>
    </div>
  );
}

function TableIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 10h18M3 14h18m-9-4v8m-7 0h14a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z" />
    </svg>
  );
}

function CheckIcon({ className }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor">
      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
    </svg>
  );
}
