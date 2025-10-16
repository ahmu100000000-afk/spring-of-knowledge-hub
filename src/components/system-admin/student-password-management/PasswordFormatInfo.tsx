import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useToast } from '@/hooks/use-toast';
import { useBranch } from '@/contexts/BranchContext';
import { apiClient } from '@/lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Separator } from '@/components/ui/separator';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import {
  Info,
  Key,
  Shield,
  Settings,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  Clock,
  Users,
  FileText,
  Eye,
  EyeOff
} from 'lucide-react';

// Type definitions
interface PasswordFormatInfo {
  format: string;
  description: string;
  example: string;
  pattern: string;
  requirements: {
    min_length: number;
    max_length: number;
    requires_numbers: boolean;
    requires_special_chars: boolean;
    case_sensitive: boolean;
  };
  statistics: {
    total_resets_today: number;
    total_resets_week: number;
    total_resets_month: number;
    most_common_reason: string;
    average_time_between_resets: string;
  };
  security_notes: string[];
  best_practices: string[];
}

interface PasswordFormatResponse {
  success: boolean;
  data?: PasswordFormatInfo;
  message?: string;
}

interface PasswordFormatInfoProps {
  compact?: boolean;
  showStatistics?: boolean;
  showSecurityNotes?: boolean;
}

export function PasswordFormatInfo({
  compact = false,
  showStatistics = true,
  showSecurityNotes = true
}: PasswordFormatInfoProps) {
  const { selectedBranch } = useBranch();
  const branchId = selectedBranch === 'all' ? undefined : selectedBranch || undefined;
  const enableQueries = !!selectedBranch;

  const { toast } = useToast();
  const [showExample, setShowExample] = useState(false);

  // Fetch password format information
  const { data: formatData, isLoading: formatLoading, refetch: refetchFormat } = useQuery({
    queryKey: ['password-format-info', branchId],
    queryFn: async () => {
      if (!branchId) return null;

      const response = await fetch(`${import.meta.env.VITE_API_URL}/admin/students/password-reset/formats`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('token')}`,
        },
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.message || 'Failed to fetch password format information');
      }

      return response.json() as Promise<PasswordFormatResponse>;
    },
    enabled: enableQueries,
  });

  const formatInfo = formatData?.data;

  const generateExamplePassword = () => {
    if (!formatInfo) return 'Loading...';

    // Generate a realistic example based on the format
    const firstName = 'Ahmed';
    const grandfatherName = 'Mohammed';
    const suffix = '321';

    return `${firstName.toLowerCase()}.${grandfatherName.toLowerCase()}${suffix}`;
  };

  if (compact) {
    return (
      <Card className="bg-gradient-to-br from-blue-50 to-indigo-50 border-blue-200 shadow-lg">
        <CardContent className="p-4">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-blue-100">
              <Key className="h-5 w-5 text-blue-600" />
            </div>
            <div className="flex-1">
              <h3 className="font-semibold text-blue-900">Password Format</h3>
              <p className="text-sm text-blue-700">{formatInfo?.format || 'firstname.grandfathername321'}</p>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowExample(!showExample)}
              className="text-blue-600 hover:text-blue-700 hover:bg-blue-50"
            >
              {showExample ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </Button>
          </div>
          {showExample && (
            <div className="mt-3 p-3 bg-white rounded-lg border border-blue-200">
              <div className="text-sm font-medium text-gray-700">Example:</div>
              <div className="font-mono text-blue-600">{generateExamplePassword()}</div>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <style jsx global>{`
        @keyframes fadeInUp {
          from {
            opacity: 0;
            transform: translateY(20px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
        .animate-fadeInUp {
          animation: fadeInUp 0.5s ease-out;
        }
      `}</style>

      {/* Header */}
      <Card className="bg-white/80 backdrop-blur-sm rounded-2xl border border-white/20 p-6 shadow-xl animate-fadeInUp">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
            <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
              <Info className="h-6 w-6 text-indigo-600" />
            </div>
            Password Format Information
          </h2>
          <p className="text-slate-600 font-medium">
            Understanding the default password format and security guidelines for student accounts
          </p>
        </div>
      </Card>

      {formatLoading ? (
        <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
          <CardContent className="flex items-center justify-center py-12">
            <RefreshCw className="h-8 w-8 animate-spin text-indigo-600" />
          </CardContent>
        </Card>
      ) : !formatInfo ? (
        <Alert className="bg-red-50 border-red-200">
          <AlertCircle className="h-4 w-4 text-red-600" />
          <AlertDescription className="text-red-800">
            {formatData?.message || 'Failed to load password format information. Please try again.'}
          </AlertDescription>
        </Alert>
      ) : (
        <Tabs defaultValue="format" className="space-y-6">
          <TabsList className="grid w-full grid-cols-4 bg-indigo-50">
            <TabsTrigger value="format" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <Settings className="h-4 w-4 mr-2" />
              Format
            </TabsTrigger>
            <TabsTrigger value="requirements" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <Shield className="h-4 w-4 mr-2" />
              Requirements
            </TabsTrigger>
            <TabsTrigger value="statistics" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <Users className="h-4 w-4 mr-2" />
              Statistics
            </TabsTrigger>
            <TabsTrigger value="security" className="data-[state=active]:bg-indigo-600 data-[state=active]:text-white">
              <FileText className="h-4 w-4 mr-2" />
              Security
            </TabsTrigger>
          </TabsList>

          {/* Format Tab */}
          <TabsContent value="format" className="space-y-6 animate-fadeInUp">
            <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
              <CardHeader className="border-b border-slate-100/50 pb-4">
                <CardTitle className="text-lg font-semibold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
                  <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
                    <Key className="h-5 w-5 text-indigo-600" />
                  </div>
                  Default Password Format
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 pt-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <h4 className="font-semibold text-gray-900 mb-2">Format Pattern</h4>
                    <Badge variant="outline" className="text-lg font-mono bg-indigo-100 text-indigo-800 border-indigo-200 p-2">
                      {formatInfo.format}
                    </Badge>
                  </div>
                  <div>
                    <h4 className="font-semibold text-gray-900 mb-2">Example</h4>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className="text-lg font-mono bg-blue-100 text-blue-800 border-blue-200 p-2">
                        {showExample ? generateExamplePassword() : '•••••••••••'}
                      </Badge>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setShowExample(!showExample)}
                        className="text-blue-600 hover:text-blue-700 hover:bg-blue-50"
                      >
                        {showExample ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </Button>
                    </div>
                  </div>
                </div>

                <Separator />

                <div>
                  <h4 className="font-semibold text-gray-900 mb-2">Description</h4>
                  <p className="text-gray-700">{formatInfo.description}</p>
                </div>

                <div>
                  <h4 className="font-semibold text-gray-900 mb-2">Technical Pattern</h4>
                  <code className="block p-3 bg-gray-100 rounded-lg text-sm font-mono">
                    {formatInfo.pattern}
                  </code>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Requirements Tab */}
          <TabsContent value="requirements" className="space-y-6 animate-fadeInUp">
            <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
              <CardHeader className="border-b border-slate-100/50 pb-4">
                <CardTitle className="text-lg font-semibold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
                  <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
                    <Shield className="h-5 w-5 text-indigo-600" />
                  </div>
                  Password Requirements
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 pt-6">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="space-y-3">
                    <h4 className="font-semibold text-gray-900">Length Requirements</h4>
                    <div className="space-y-2">
                      <div className="flex items-center justify-between p-3 bg-indigo-50 rounded-lg">
                        <span className="font-medium">Minimum Length</span>
                        <Badge variant="outline">{formatInfo.requirements.min_length} characters</Badge>
                      </div>
                      <div className="flex items-center justify-between p-3 bg-indigo-50 rounded-lg">
                        <span className="font-medium">Maximum Length</span>
                        <Badge variant="outline">{formatInfo.requirements.max_length} characters</Badge>
                      </div>
                    </div>
                  </div>

                  <div className="space-y-3">
                    <h4 className="font-semibold text-gray-900">Character Requirements</h4>
                    <div className="space-y-2">
                      <div className="flex items-center justify-between p-3 bg-indigo-50 rounded-lg">
                        <span className="font-medium">Requires Numbers</span>
                        <Badge variant={formatInfo.requirements.requires_numbers ? "default" : "outline"}>
                          {formatInfo.requirements.requires_numbers ? 'Yes' : 'No'}
                        </Badge>
                      </div>
                      <div className="flex items-center justify-between p-3 bg-indigo-50 rounded-lg">
                        <span className="font-medium">Special Characters</span>
                        <Badge variant={formatInfo.requirements.requires_special_chars ? "default" : "outline"}>
                          {formatInfo.requirements.requires_special_chars ? 'Yes' : 'No'}
                        </Badge>
                      </div>
                      <div className="flex items-center justify-between p-3 bg-indigo-50 rounded-lg">
                        <span className="font-medium">Case Sensitive</span>
                        <Badge variant={formatInfo.requirements.case_sensitive ? "default" : "outline"}>
                          {formatInfo.requirements.case_sensitive ? 'Yes' : 'No'}
                        </Badge>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Statistics Tab */}
          <TabsContent value="statistics" className="space-y-6 animate-fadeInUp">
            {showStatistics && (
              <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
                <CardHeader className="border-b border-slate-100/50 pb-4">
                  <CardTitle className="text-lg font-semibold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
                      <Users className="h-5 w-5 text-indigo-600" />
                    </div>
                    Password Reset Statistics
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 pt-6">
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="p-4 bg-gradient-to-br from-blue-50 to-indigo-50 rounded-lg border border-blue-200">
                      <div className="flex items-center gap-2 mb-2">
                        <Clock className="h-4 w-4 text-blue-600" />
                        <span className="text-sm font-medium text-gray-600">Today</span>
                      </div>
                      <div className="text-2xl font-bold text-blue-700">{formatInfo.statistics.total_resets_today}</div>
                      <div className="text-sm text-gray-600">Password resets</div>
                    </div>

                    <div className="p-4 bg-gradient-to-br from-purple-50 to-pink-50 rounded-lg border border-purple-200">
                      <div className="flex items-center gap-2 mb-2">
                        <RefreshCw className="h-4 w-4 text-purple-600" />
                        <span className="text-sm font-medium text-gray-600">This Week</span>
                      </div>
                      <div className="text-2xl font-bold text-purple-700">{formatInfo.statistics.total_resets_week}</div>
                      <div className="text-sm text-gray-600">Password resets</div>
                    </div>

                    <div className="p-4 bg-gradient-to-br from-green-50 to-emerald-50 rounded-lg border border-green-200">
                      <div className="flex items-center gap-2 mb-2">
                        <CheckCircle2 className="h-4 w-4 text-green-600" />
                        <span className="text-sm font-medium text-gray-600">This Month</span>
                      </div>
                      <div className="text-2xl font-bold text-green-700">{formatInfo.statistics.total_resets_month}</div>
                      <div className="text-sm text-gray-600">Password resets</div>
                    </div>
                  </div>

                  <Separator />

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
                      <h4 className="font-semibold text-gray-900 mb-2">Most Common Reset Reason</h4>
                      <p className="text-gray-700">{formatInfo.statistics.most_common_reason}</p>
                    </div>

                    <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
                      <h4 className="font-semibold text-gray-900 mb-2">Average Time Between Resets</h4>
                      <p className="text-gray-700">{formatInfo.statistics.average_time_between_resets}</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Security Tab */}
          <TabsContent value="security" className="space-y-6 animate-fadeInUp">
            {showSecurityNotes && (
              <>
                <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
                  <CardHeader className="border-b border-slate-100/50 pb-4">
                    <CardTitle className="text-lg font-semibold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
                      <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
                        <Shield className="h-5 w-5 text-indigo-600" />
                      </div>
                      Security Notes
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4 pt-6">
                    <div className="space-y-3">
                      {formatInfo.security_notes.map((note, index) => (
                        <Alert key={index} className="bg-amber-50 border-amber-200">
                          <AlertCircle className="h-4 w-4 text-amber-600" />
                          <AlertDescription className="text-amber-800">
                            {note}
                          </AlertDescription>
                        </Alert>
                      ))}
                    </div>
                  </CardContent>
                </Card>

                <Card className="bg-white/80 backdrop-blur-sm border-white/20 shadow-xl">
                  <CardHeader className="border-b border-slate-100/50 pb-4">
                    <CardTitle className="text-lg font-semibold bg-gradient-to-r from-indigo-700 to-blue-700 bg-clip-text text-transparent flex items-center gap-2">
                      <div className="p-2 rounded-xl bg-gradient-to-br from-indigo-100 to-blue-100 border border-indigo-200/50">
                    <FileText className="h-5 w-5 text-indigo-600" />
                  </div>
                  Best Practices
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4 pt-6">
                <div className="space-y-3">
                  {formatInfo.best_practices.map((practice, index) => (
                    <div key={index} className="flex items-start gap-3 p-3 bg-green-50 rounded-lg border border-green-200">
                      <CheckCircle2 className="h-5 w-5 text-green-600 mt-0.5 flex-shrink-0" />
                      <p className="text-green-800">{practice}</p>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          </>
        )}
      </TabsContent>
    </Tabs>
  )}
</div>
  );
}