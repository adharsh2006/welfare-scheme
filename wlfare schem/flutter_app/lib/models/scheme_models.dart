class SchemeRecord {
  final String schemeId;
  final String schemeName;
  final String? schemeShortName;
  final String schemeCategory;
  final String classification;
  final String? stateName;
  final String ministryOrDepartment;
  final String targetBeneficiaries;
  final String genderEligibility;
  final String ageRequirements;
  final String incomeRequirements;
  final String casteCategoryRequirements;
  final String educationRequirements;
  final String occupationRequirements;
  final String ruralUrbanRequirements;
  final String financialBenefits;
  final List<String> requiredDocuments;
  final String applicationProcedure;
  final String applicationUrl;
  final String applicationDeadline;
  final String officialSourceUrl;
  final String lastVerifiedDate;
  final String docVersion;
  final String? tamilSummary;

  SchemeRecord({
    required this.schemeId,
    required this.schemeName,
    this.schemeShortName,
    required this.schemeCategory,
    required this.classification,
    this.stateName,
    required this.ministryOrDepartment,
    required this.targetBeneficiaries,
    required this.genderEligibility,
    required this.ageRequirements,
    required this.incomeRequirements,
    required this.casteCategoryRequirements,
    required this.educationRequirements,
    required this.occupationRequirements,
    required this.ruralUrbanRequirements,
    required this.financialBenefits,
    required this.requiredDocuments,
    required this.applicationProcedure,
    required this.applicationUrl,
    required this.applicationDeadline,
    required this.officialSourceUrl,
    required this.lastVerifiedDate,
    required this.docVersion,
    this.tamilSummary,
  });

  factory SchemeRecord.fromJson(Map<String, dynamic> j) => SchemeRecord(
        schemeId: j['scheme_id'] ?? '',
        schemeName: j['scheme_name'] ?? '',
        schemeShortName: j['scheme_short_name'],
        schemeCategory: j['scheme_category'] ?? 'UNKNOWN',
        classification: j['classification'] ?? 'Central',
        stateName: j['state_name'],
        ministryOrDepartment: j['ministry_or_department'] ?? 'UNKNOWN',
        targetBeneficiaries: j['target_beneficiaries'] ?? 'UNKNOWN',
        genderEligibility: j['gender_eligibility'] ?? 'UNKNOWN',
        ageRequirements: j['age_requirements'] ?? 'UNKNOWN',
        incomeRequirements: j['income_requirements'] ?? 'UNKNOWN',
        casteCategoryRequirements: j['caste_category_requirements'] ?? 'UNKNOWN',
        educationRequirements: j['education_requirements'] ?? 'UNKNOWN',
        occupationRequirements: j['occupation_requirements'] ?? 'UNKNOWN',
        ruralUrbanRequirements: j['rural_urban_requirements'] ?? 'UNKNOWN',
        financialBenefits: j['financial_benefits'] ?? 'UNKNOWN',
        requiredDocuments: List<String>.from(j['required_documents'] ?? []),
        applicationProcedure: j['application_procedure'] ?? 'UNKNOWN',
        applicationUrl: j['application_url'] ?? 'UNKNOWN',
        applicationDeadline: j['application_deadline'] ?? 'UNKNOWN',
        officialSourceUrl: j['official_source_url'] ?? 'UNKNOWN',
        lastVerifiedDate: j['last_verified_date'] ?? 'UNKNOWN',
        docVersion: j['doc_version'] ?? '1.0',
        tamilSummary: j['tamil_summary'],
      );
}

class ClaimVerification {
  final int claimId;
  final String text;
  final String riskType;
  final String nliLabel;
  final double entailmentScore;
  final bool citationVerified;
  final String supportingSourceUrl;

  ClaimVerification({
    required this.claimId,
    required this.text,
    required this.riskType,
    required this.nliLabel,
    required this.entailmentScore,
    required this.citationVerified,
    required this.supportingSourceUrl,
  });

  factory ClaimVerification.fromJson(Map<String, dynamic> j) => ClaimVerification(
        claimId: j['claim_id'] ?? 0,
        text: j['text'] ?? '',
        riskType: j['risk_type'] ?? 'general',
        nliLabel: j['nli_label'] ?? 'Neutral',
        entailmentScore: (j['entailment_score'] ?? 0).toDouble(),
        citationVerified: j['citation_verified'] ?? false,
        supportingSourceUrl: j['supporting_source_url'] ?? 'UNKNOWN',
      );
}

class AskResponse {
  final String query;
  final String answerEn;
  final String? answerTa;
  final String decision;
  final double citationSupportRate;
  final double totalLatencyMs;
  final List<ClaimVerification> claims;
  final List<Map<String, dynamic>> sources;
  final List<String> followUpQuestions;
  final bool usedLiveSource;
  final bool hasLiveConflict;

  AskResponse({
    required this.query,
    required this.answerEn,
    this.answerTa,
    required this.decision,
    required this.citationSupportRate,
    required this.totalLatencyMs,
    required this.claims,
    required this.sources,
    this.followUpQuestions = const [],
    this.usedLiveSource = false,
    this.hasLiveConflict = false,
  });

  factory AskResponse.fromJson(Map<String, dynamic> j) {
    final ver = j['verification'] ?? {};
    final live = j['live_retrieval'] ?? {};
    final conflict = j['conflict_resolution'] ?? {};
    return AskResponse(
      query: j['query'] ?? '',
      answerEn: j['answer_en'] ?? '',
      answerTa: j['answer_ta'],
      decision: ver['decision'] ?? 'ABSTAIN',
      citationSupportRate: (ver['citation_support_rate'] ?? 0).toDouble(),
      totalLatencyMs: (j['total_latency_ms'] ?? 0).toDouble(),
      claims: (ver['claims'] as List? ?? [])
          .map((e) => ClaimVerification.fromJson(e))
          .toList(),
      sources: List<Map<String, dynamic>>.from(j['sources'] ?? []),
      followUpQuestions: List<String>.from(j['follow_up_questions'] ?? []),
      usedLiveSource: live['used_live_source'] == true,
      hasLiveConflict: conflict['has_conflict'] == true,
    );
  }
}

class DiscoveryMatch {
  final String schemeId;
  final String schemeName;
  final String classification;
  final String? stateName;
  final String ministry;
  final String schemeCategory;
  final String status;
  final String statusLabel;
  final String mainBenefit;
  final List<String> satisfiedConditions;
  final List<String> unknownConditions;
  final List<String> unmetConditions;
  final List<String> whyItMatches;
  final List<String> missingInformation;
  final List<String> requiredDocuments;
  final String officialApplicationUrl;
  final String supportingOfficialSource;
  final String lastVerifiedDate;

  DiscoveryMatch({
    required this.schemeId,
    required this.schemeName,
    required this.classification,
    this.stateName,
    required this.ministry,
    required this.schemeCategory,
    required this.status,
    required this.statusLabel,
    required this.mainBenefit,
    required this.satisfiedConditions,
    required this.unknownConditions,
    required this.unmetConditions,
    required this.whyItMatches,
    required this.missingInformation,
    required this.requiredDocuments,
    required this.officialApplicationUrl,
    required this.supportingOfficialSource,
    required this.lastVerifiedDate,
  });

  factory DiscoveryMatch.fromJson(Map<String, dynamic> j) => DiscoveryMatch(
        schemeId: j['scheme_id'] ?? '',
        schemeName: j['scheme_name'] ?? '',
        classification: j['classification'] ?? 'Central',
        stateName: j['state_name'],
        ministry: j['ministry'] ?? 'UNKNOWN',
        schemeCategory: j['scheme_category'] ?? 'UNKNOWN',
        status: j['status'] ?? '',
        statusLabel: j['status_label'] ?? j['status'] ?? '',
        mainBenefit: j['main_benefit'] ?? 'UNKNOWN',
        satisfiedConditions: List<String>.from(j['satisfied_conditions'] ?? j['why_it_matches'] ?? []),
        unknownConditions: List<String>.from(j['unknown_conditions'] ?? []),
        unmetConditions: List<String>.from(j['unmet_conditions'] ?? []),
        whyItMatches: List<String>.from(j['why_it_matches'] ?? []),
        missingInformation: List<String>.from(j['missing_information'] ?? j['missing_fields'] ?? []),
        requiredDocuments: List<String>.from(j['required_documents'] ?? []),
        officialApplicationUrl: j['official_application_url'] ?? 'UNKNOWN',
        supportingOfficialSource: j['supporting_official_source'] ?? 'UNKNOWN',
        lastVerifiedDate: j['last_verified_date'] ?? 'UNKNOWN',
      );
}
