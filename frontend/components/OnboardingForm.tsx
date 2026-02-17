/**
 * Onboarding form component - Always visible, fills progressively
 */
'use client';

export interface FormFieldData {
  name: string;
  label: string;
  value: string;
  filled?: boolean;
}

interface OnboardingFormProps {
  fields: Record<string, FormFieldData>;
  onConfirm?: () => void;
}

// All required fields to display (8 fields - removed Employee ID)
const ALL_FIELDS = [
  { name: 'full_name', label: 'Full Name' },
  { name: 'dob', label: 'Date of Birth' },
  { name: 'email', label: 'Email Address' },
  { name: 'phone', label: 'Phone Number' },
  { name: 'position', label: 'Job Position' },
  { name: 'department', label: 'Department' },
  { name: 'start_date', label: 'Start Date' },
  { name: 'manager_name', label: 'Manager Name' },
];

export function OnboardingForm({ fields, onConfirm }: OnboardingFormProps) {
  return (
    <div className="h-full p-6 bg-white rounded-lg shadow-lg border-2 border-gray-200 overflow-y-auto">
      <h2 className="text-2xl font-bold mb-6 flex items-center sticky top-0 bg-white pb-4">
        <span className="text-3xl mr-3">📋</span>
        Employee Onboarding Form
      </h2>

      <div className="grid grid-cols-2 gap-4">
        {ALL_FIELDS.map((field) => {
          const fieldData = fields[field.name];
          const isFilled = fieldData?.filled || false;
          const value = fieldData?.value || '';

          return (
            <div
              key={field.name}
              className={`transform transition-all duration-300 ${
                isFilled ? 'scale-100' : 'scale-100'
              }`}
            >
              <label className="block text-sm font-medium text-gray-700 mb-1">
                {field.label}
              </label>
              <div className="relative">
                <input
                  type="text"
                  value={value}
                  readOnly
                  placeholder={isFilled ? '' : 'Waiting...'}
                  className={`w-full px-4 py-2 border-2 rounded-lg transition-all duration-300 ${
                    isFilled
                      ? 'border-green-400 bg-green-50 text-gray-900 font-medium'
                      : 'border-gray-300 bg-gray-50 text-gray-400'
                  }`}
                />
                {isFilled && (
                  <span className="absolute right-3 top-1/2 transform -translate-y-1/2 text-green-600 text-xl animate-bounce">
                    ✓
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {ALL_FIELDS.every(field => fields[field.name]?.filled) && (
        <div className="mt-6">
          <button
            onClick={onConfirm}
            className="w-full px-6 py-4 bg-gradient-to-r from-green-500 to-emerald-500 text-white rounded-lg font-bold text-lg hover:from-green-600 hover:to-emerald-600 transition-all duration-300 transform hover:scale-105 shadow-lg"
          >
            ✅ Confirm & Submit Onboarding
          </button>
        </div>
      )}
    </div>
  );
}
