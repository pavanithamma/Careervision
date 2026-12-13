import { useState } from 'react';
import { ArrowRight, BookOpen, FileUp, GraduationCap, Sparkles } from 'lucide-react';
import { api } from '../api';

const INTEREST_OPTIONS = [
  'Machine Learning',
  'Artificial Intelligence',
  'Data Science',
  'Data Analytics',
  'Backend Engineering',
  'Web Development',
  'Full Stack',
  'Frontend',
  'Cloud Computing',
  'Cybersecurity',
  'NLP',
];

const STARTER_SKILLS = [
  'Python',
  'C',
  'C++',
  'Java',
  'JavaScript',
  'HTML',
  'CSS',
  'SQL',
  'Git',
  'Data Structures',
  'Algorithms',
  'Pandas',
  'NumPy',
  'React',
  'Linux',
  'Excel',
];

export default function OnboardingSurvey({ data, onCompleted }) {
  const { profile, roles } = data;
  const [choice, setChoice] = useState('choose'); // 'choose' | 'survey'
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const [degree, setDegree] = useState(profile?.degree || 'B.Tech Computer Science & Engineering');
  const [gradYear, setGradYear] = useState(profile?.graduation_year || '2029');
  const [targetRole, setTargetRole] = useState(roles?.[0]?.title || 'Machine Learning Engineer');
  const [interests, setInterests] = useState([]);
  const [skills, setSkills] = useState([]);

  const handleResumeUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      await api.uploadResume(file);
      await onCompleted();
    } catch (err) {
      setError(err.message || 'Could not parse resume.');
    } finally {
      setUploading(false);
    }
  };

  const toggleItem = (list, setList, val) => {
    setList(list.includes(val) ? list.filter((x) => x !== val) : [...list, val]);
  };

  const handleSurveySubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await api.submitOnboardingSurvey({
        degree,
        graduation_year: gradYear,
        target_role: targetRole,
        interests,
        skills,
      });
      await onCompleted();
    } catch (err) {
      setError(err.message || 'Failed to save onboarding survey.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-3xl w-full bg-white rounded-3xl border border-slate-200 p-8 shadow-sm space-y-6">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center text-white">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-slate-900">
              Welcome, {profile?.full_name || 'Student'}! Let&apos;s personalize CareerVision
            </h2>
            <p className="text-xs text-slate-500">
              Upload your resume if you have one, or take a 30-second starter survey (great for 1st/2nd-year students).
            </p>
          </div>
        </div>

        {error && (
          <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 font-medium">
            {error}
          </div>
        )}

        {choice === 'choose' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            <label className="p-6 rounded-2xl border-2 border-dashed border-indigo-200 bg-indigo-50/40 hover:bg-indigo-50 cursor-pointer transition flex flex-col justify-between">
              <div>
                <FileUp className="w-8 h-8 text-indigo-600 mb-3" />
                <h3 className="font-bold text-slate-900">I have a Resume (PDF / DOCX)</h3>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  We will extract your skills, projects, education, and certifications automatically and jump straight into your dashboard.
                </p>
              </div>
              <div className="mt-5 text-xs font-bold text-indigo-700">
                {uploading ? 'Analyzing resume...' : 'Click to upload resume →'}
              </div>
              <input type="file" accept=".pdf,.docx" onChange={handleResumeUpload} className="hidden" disabled={uploading} />
            </label>

            <button
              type="button"
              onClick={() => setChoice('survey')}
              className="p-6 rounded-2xl border border-slate-200 bg-slate-50/70 hover:border-indigo-300 hover:bg-white text-left transition flex flex-col justify-between"
            >
              <div>
                <GraduationCap className="w-8 h-8 text-violet-600 mb-3" />
                <h3 className="font-bold text-slate-900">No Resume Yet (1st / 2nd Year)</h3>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  Answer a quick survey about your interests, coursework, and career goals so we can build your roadmap from scratch.
                </p>
              </div>
              <div className="mt-5 text-xs font-bold text-violet-700 inline-flex items-center gap-1">
                Take Starter Survey <ArrowRight className="w-3.5 h-3.5" />
              </div>
            </button>
          </div>
        )}

        {choice === 'survey' && (
          <form onSubmit={handleSurveySubmit} className="space-y-5">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Degree / Stream</label>
                <input
                  value={degree}
                  onChange={(e) => setDegree(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Expected Graduation</label>
                <select
                  value={gradYear}
                  onChange={(e) => setGradYear(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
                >
                  {['2026', '2027', '2028', '2029', '2030'].map((y) => (
                    <option key={y} value={y}>
                      {y}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Career Track to Explore</label>
                <select
                  value={targetRole}
                  onChange={(e) => setTargetRole(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm bg-white"
                >
                  {(roles || []).map((r) => (
                    <option key={r.id} value={r.title}>
                      {r.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-2">
                1. Which areas excite you most?
              </label>
              <div className="flex flex-wrap gap-1.5">
                {INTEREST_OPTIONS.map((tag) => {
                  const active = interests.includes(tag);
                  return (
                    <button
                      type="button"
                      key={tag}
                      onClick={() => toggleItem(interests, setInterests, tag)}
                      className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                        active ? 'bg-indigo-600 text-white border-indigo-600' : 'bg-slate-50 text-slate-700 border-slate-200'
                      }`}
                    >
                      {tag}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-2">
                2. Which skills or subjects have you already touched? (Leave empty if complete beginner)
              </label>
              <div className="flex flex-wrap gap-1.5">
                {STARTER_SKILLS.map((sk) => {
                  const active = skills.includes(sk);
                  return (
                    <button
                      type="button"
                      key={sk}
                      onClick={() => toggleItem(skills, setSkills, sk)}
                      className={`px-3 py-1.5 rounded-full text-xs font-medium border transition ${
                        active ? 'bg-emerald-600 text-white border-emerald-600' : 'bg-slate-50 text-slate-700 border-slate-200'
                      }`}
                    >
                      {sk}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                onClick={() => setChoice('choose')}
                className="text-xs font-semibold text-slate-500 hover:text-slate-800"
              >
                ← Back
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold inline-flex items-center gap-2"
              >
                <BookOpen className="w-4 h-4" />
                {saving ? 'Building Roadmap...' : 'Build My Career Workspace'}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
