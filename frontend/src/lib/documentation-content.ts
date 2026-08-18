export type DocumentationLocale = 'en' | 'fr';

export function resolveDocumentationLocale(locale?: string | null): DocumentationLocale {
	return locale?.toLowerCase().split('-')[0] === 'fr' ? 'fr' : 'en';
}

const shared = {
	roleCodes: [
		'BI-RL-ADM',
		'BI-RL-DMA',
		'BI-RL-ANA',
		'BI-RL-APP',
		'BI-RL-AUD',
		'BI-RL-ADE',
		'BI-RL-TPR'
	],
	validationObjects: [
		'Audits',
		'Risk assessments',
		'BIA',
		'CRQ studies',
		'EBIOS RM studies',
		'Third-party assessments',
		'Findings tracking',
		'Evidences',
		'Security exceptions',
		'Policies',
		'Processings',
		'Accreditations',
		'Contracts'
	]
};

export const documentationContent = {
	en: {
		meta: {
			eyebrow: 'Ooredoo operational guide',
			title: 'Using the platform day to day',
			intro:
				'This guide explains access management and the main workflows used to prepare, execute, review and approve GRC records.',
			notice: 'Access always remains limited to the domains assigned to the user.',
			readOnly: 'Read-only documentation'
		},
		navigation: [
			['access', 'Access'],
			['roles', 'Roles'],
			['validation', 'Validation'],
			['audit', 'Audit'],
			['third-party', 'Third parties'],
			['contract', 'Contract'],
			['diagnostics', 'Diagnostics']
		],
		access: {
			title: '1. Understand access',
			subtitle: 'The rule to remember: identity + role + domain.',
			concepts: [
				{
					title: 'Domain',
					text: 'The organizational container and security boundary. Objects belong to a domain, which can contain subdomains.'
				},
				{
					title: 'Perimeter',
					text: 'The business or technical scope of an assessment. It belongs to a domain but does not grant access by itself.'
				},
				{
					title: 'Role assignment',
					text: 'Associates a user or group with a role and one or more domains. Recursion extends access to child domains.'
				}
			],
			headers: ['Element', 'Role in the platform', 'Example'],
			rows: [
				['Domain', 'Separates responsibilities and data.', 'Ooredoo LAB, Tunis'],
				['Perimeter', 'Describes what is assessed.', 'E-commerce, Smart Fridge'],
				['Group', 'Gives the same access to several users.', 'Ooredoo LAB - Approver'],
				[
					'Permission',
					'Authorizes an action: view, add, change, delete, approve or transition a status.',
					'change_validationflow'
				]
			],
			links: {
				domains: 'Domains',
				perimeters: 'Perimeters',
				users: 'Users',
				groups: 'Groups',
				assignments: 'Role assignments'
			}
		},
		roles: {
			title: '2. Choose the right role',
			subtitle: 'Built-in roles are predefined permission sets.',
			headers: ['Role', 'Purpose', 'Recommended use'],
			items: [
				{
					name: 'Administrator',
					purpose: 'Configures the platform and administers all objects, users and access.',
					use: 'Global configuration, user creation, domain management and supervision.'
				},
				{
					name: 'Domain manager',
					purpose: 'Administers GRC objects and organization in assigned domains.',
					use: 'Local management of audits, risks, third parties and teams.'
				},
				{
					name: 'Analyst',
					purpose: 'Creates, analyzes and updates GRC objects within the authorized scope.',
					use: 'Audits, risks, controls, evidences, action plans and validation requests.'
				},
				{
					name: 'Approver',
					purpose: 'Reviews records and makes decisions explicitly assigned to them.',
					use: 'Validation, risk acceptance and review of submitted responses.'
				},
				{
					name: 'Reader',
					purpose: 'Has read-only access within the covered domain.',
					use: 'Consultation, reporting and control without modification.'
				},
				{
					name: 'Respondent',
					purpose: 'Processes only assigned requirements and supplies requested information.',
					use: 'Audit responses, comments, evidences and authorized applied controls.'
				},
				{
					name: 'Third-party respondent',
					purpose: 'Answers a third-party assessment questionnaire in a restricted workspace.',
					use: 'Responses, comments and evidences related only to their assignments.'
				}
			],
			important:
				'Being named as an author, reviewer or approver does not grant access by itself. The user must also have the required role on the correct domain.'
		},
		validation: {
			title: '3. The three review workflows',
			subtitle: 'They address different needs and should not be confused.',
			flows: [
				{
					title: 'Requirement assignment',
					text: 'Delegates part of an audit to a respondent. The respondent submits answers; a reviewer closes them or requests changes.'
				},
				{
					title: 'Validation request',
					text: 'Submits a completed object to a specific approver, who accepts, rejects or requests changes.'
				},
				{
					title: 'Risk acceptance',
					text: 'A workflow dedicated to risk scenarios. Only the designated approver with access to the scenario domain can decide.'
				}
			],
			cycleTitle: 'Validation request lifecycle',
			steps: [
				'Open the object details and select Request validation.',
				'Select an approver who has the Approver role on the relevant domain.',
				'The request becomes Submitted and appears in the approver tasks.',
				'The approver selects Accept, Reject or Request changes.',
				'After a change request, the requester corrects and resubmits or abandons it.'
			],
			objectsTitle: 'Supported objects',
			objects: shared.validationObjects,
			lockNote:
				'After validation is accepted, the platform automatically locks audits, risk assessments, BIAs and findings assessments.'
		},
		audit: {
			title: '4. Perform and review an audit',
			steps: [
				[
					'Prepare',
					'Create the audit and choose its domain, perimeter, framework, authors and reviewers.'
				],
				[
					'Start',
					'Move the audit from Planned to In progress. Authors assess directly or create assignments.'
				],
				['Assign', 'Select requirements, then choose a user or team and activate the assignment.'],
				['Answer', 'The respondent answers, attaches evidences and submits the assignment.'],
				['Review', 'An authorized reviewer closes the assignment or requests changes.'],
				[
					'Finalize',
					'Move the audit to In review and then Done. Start formal validation when traceable approval is required.'
				]
			],
			statusTitle: 'Assignment statuses',
			statusFlow: 'Draft → In progress → Submitted → Closed',
			statusNote: 'The reviewer can request changes before the respondent resubmits.'
		},
		thirdParty: {
			title: '5. Assess a third party',
			headers: ['Stage', 'Actor', 'Required access', 'Action'],
			rows: [
				[
					'Preparation',
					'Manager / Analyst',
					'Rights on the entity and assessment',
					'Create the entity, representative and entity assessment.'
				],
				[
					'Assignment',
					'Author / Reviewer',
					'Access to the linked audit and assignments',
					'Assign requirements and move the assessment to In progress.'
				],
				[
					'Response',
					'Representative',
					'Active account and third-party role',
					'Answer, comment, attach evidences and submit.'
				],
				[
					'Review',
					'Reviewer',
					'Authorized role on the domain',
					'Review responses, close them or request changes.'
				],
				[
					'Final approval',
					'Designated approver',
					'Approver role on the domain',
					'Process the formal validation request when present.'
				]
			],
			note: 'The representative should see only their questionnaires, responses and evidences. Their account, role, assignment and audit status must all be consistent.'
		},
		contract: {
			title: '6. Validate a contract',
			steps: [
				['Draft', 'Create or edit the contract in its domain.'],
				['Request', 'Open Request validation from the details page.'],
				['Decide', 'The designated approver accepts, rejects or requests a correction.'],
				['Trace', 'The request and all events remain available in Validation flows.']
			],
			note: 'The same principle applies to risk assessments, BIAs, CRQ and EBIOS RM studies, findings tracking, evidences, exceptions, policies, processings and accreditations.'
		},
		diagnostics: {
			title: '7. Quick diagnostics',
			headers: ['Symptom', 'Checks'],
			items: [
				[
					'A user sees no objects',
					'Check their group or role assignment, covered domain and recursion setting.'
				],
				[
					'The validation button is absent',
					'Check the permission, object status and designated approver.'
				],
				[
					'A third party cannot see a questionnaire',
					'Check the representative, active account, assignment and audit status.'
				],
				[
					'A perimeter is unavailable',
					'Check that it belongs to the selected domain and the user can read that domain.'
				],
				[
					'An answer can no longer be edited',
					'Check whether the assignment was submitted or closed, or the object was locked.'
				]
			],
			checklistTitle: 'Before starting a task',
			checklist: [
				'The domain and perimeter are correct.',
				'Each participant has the appropriate role on that domain.',
				'Authors, reviewers, respondents and approvers are explicitly selected.',
				'The current status allows the expected action.'
			],
			leastPrivilegeTitle: 'Least privilege principle',
			leastPrivilege:
				'Assign roles at the narrowest possible level. Enable recursion only when access to every child domain is genuinely required, and review assignments regularly.'
		}
	},
	fr: {
		meta: {
			eyebrow: 'Guide opérationnel Ooredoo',
			title: 'Utiliser la plateforme au quotidien',
			intro:
				'Ce guide explique la gestion des accès et les principaux circuits utilisés pour préparer, exécuter, faire revoir et valider les dossiers GRC.',
			notice: 'Les droits restent toujours limités aux domaines attribués à l’utilisateur.',
			readOnly: 'Documentation en lecture seule'
		},
		navigation: [
			['access', 'Accès'],
			['roles', 'Rôles'],
			['validation', 'Validation'],
			['audit', 'Audit'],
			['third-party', 'Tiers'],
			['contract', 'Contrat'],
			['diagnostics', 'Diagnostic']
		],
		access: {
			title: '1. Comprendre les accès',
			subtitle: 'La règle à retenir : identité + rôle + domaine.',
			concepts: [
				{
					title: 'Domaine',
					text: 'Conteneur organisationnel et frontière de sécurité. Les objets appartiennent à un domaine, qui peut contenir des sous-domaines.'
				},
				{
					title: 'Périmètre',
					text: 'Portée métier ou technique d’une évaluation. Il appartient à un domaine mais ne donne pas, à lui seul, un droit d’accès.'
				},
				{
					title: 'Affectation de rôle',
					text: 'Associe un utilisateur ou un groupe à un rôle et à un ou plusieurs domaines. La récursivité étend l’accès aux sous-domaines.'
				}
			],
			headers: ['Élément', 'Rôle dans la plateforme', 'Exemple'],
			rows: [
				['Domaine', 'Sépare les responsabilités et les données.', 'LAB Ooredoo, Tunis'],
				['Périmètre', 'Décrit ce qui est évalué.', 'E-commerce, Smart Fridge'],
				['Groupe', 'Donne le même accès à plusieurs utilisateurs.', 'LAB Ooredoo - Approver'],
				[
					'Permission',
					'Autorise une action : voir, ajouter, modifier, supprimer, approuver ou faire évoluer un statut.',
					'change_validationflow'
				]
			],
			links: {
				domains: 'Domaines',
				perimeters: 'Périmètres',
				users: 'Utilisateurs',
				groups: 'Groupes',
				assignments: 'Affectations'
			}
		},
		roles: {
			title: '2. Choisir le bon rôle',
			subtitle: 'Les rôles intégrés sont des ensembles prédéfinis de permissions.',
			headers: ['Rôle', 'Finalité', 'Usage conseillé'],
			items: [
				{
					name: 'Administrateur',
					purpose:
						'Configure la plateforme et administre l’ensemble des objets, utilisateurs et accès.',
					use: 'Configuration globale, création des utilisateurs, gestion des domaines et supervision.'
				},
				{
					name: 'Gestionnaire de domaine',
					purpose: 'Administre les objets GRC et l’organisation dans les domaines attribués.',
					use: 'Gestion locale des audits, risques, tiers et équipes.'
				},
				{
					name: 'Analyste',
					purpose: 'Crée, analyse et met à jour les objets GRC de son périmètre autorisé.',
					use: 'Audits, risques, mesures, preuves, plans d’action et demandes de validation.'
				},
				{
					name: 'Approbateur',
					purpose:
						'Consulte les dossiers et prend les décisions qui lui sont explicitement attribuées.',
					use: 'Validation, acceptation de risque et revue des réponses soumises.'
				},
				{
					name: 'Lecteur',
					purpose: 'Dispose d’un accès en lecture seule dans le domaine couvert.',
					use: 'Consultation, reporting et contrôle sans modification.'
				},
				{
					name: 'Répondant',
					purpose: 'Traite uniquement les exigences affectées et fournit les éléments demandés.',
					use: 'Réponses d’audit, commentaires, preuves et mesures appliquées autorisées.'
				},
				{
					name: 'Répondant tiers',
					purpose: 'Répond au questionnaire d’une évaluation de tiers dans un espace restreint.',
					use: 'Réponses, commentaires et preuves liées uniquement à ses affectations.'
				}
			],
			important:
				'Être nommé auteur, reviewer ou approbateur ne donne pas l’accès à lui seul. L’utilisateur doit aussi posséder le rôle requis sur le bon domaine.'
		},
		validation: {
			title: '3. Les trois circuits de revue',
			subtitle: 'Ils répondent à des besoins différents et ne doivent pas être confondus.',
			flows: [
				{
					title: 'Affectation d’exigences',
					text: 'Délègue une partie d’un audit à un répondant. Le répondant soumet ses réponses ; un reviewer les clôture ou demande des changements.'
				},
				{
					title: 'Demande de validation',
					text: 'Soumet un objet terminé à un approbateur précis, qui accepte, rejette ou demande des changements.'
				},
				{
					title: 'Acceptation de risque',
					text: 'Circuit dédié aux scénarios de risque. Seul l’approbateur désigné ayant accès au domaine du scénario peut décider.'
				}
			],
			cycleTitle: 'Cycle d’une demande de validation',
			steps: [
				'Ouvrir le détail de l’objet et sélectionner Request validation.',
				'Sélectionner un approbateur ayant le rôle Approbateur sur le domaine concerné.',
				'La demande passe à Submitted et apparaît dans les tâches de l’approbateur.',
				'L’approbateur sélectionne Accept, Reject ou Request changes.',
				'Après une demande de changement, le demandeur corrige et resoumet ou abandonne.'
			],
			objectsTitle: 'Objets pris en charge',
			objects: [
				'Audits',
				'Évaluations de risques',
				'BIA',
				'Études CRQ',
				'Études EBIOS RM',
				'Évaluations de tiers',
				'Suivis des constats',
				'Preuves',
				'Exceptions de sécurité',
				'Politiques',
				'Traitements',
				'Accréditations',
				'Contrats'
			],
			lockNote:
				'Après l’acceptation d’une validation, la plateforme verrouille automatiquement les audits, évaluations de risques, BIA et suivis des constats.'
		},
		audit: {
			title: '4. Réaliser et faire revoir un audit',
			steps: [
				[
					'Préparer',
					'Créer l’audit et choisir son domaine, son périmètre, son référentiel, ses auteurs et ses reviewers.'
				],
				[
					'Démarrer',
					'Passer l’audit de Planned à In progress. Les auteurs évaluent directement ou créent des affectations.'
				],
				[
					'Affecter',
					'Sélectionner les exigences, puis choisir un utilisateur ou une équipe et activer l’affectation.'
				],
				[
					'Répondre',
					'Le répondant renseigne ses réponses, joint des preuves et soumet l’affectation.'
				],
				['Revoir', 'Un reviewer autorisé clôture l’affectation ou demande des changements.'],
				[
					'Finaliser',
					'Passer l’audit à In review puis Done. Lancer une validation formelle si une approbation traçable est requise.'
				]
			],
			statusTitle: 'Statuts d’une affectation',
			statusFlow: 'Draft → In progress → Submitted → Closed',
			statusNote: 'Le reviewer peut demander des changements avant une nouvelle soumission.'
		},
		thirdParty: {
			title: '5. Évaluer un tiers',
			headers: ['Étape', 'Intervenant', 'Accès nécessaire', 'Action'],
			rows: [
				[
					'Préparation',
					'Gestionnaire / Analyste',
					'Droits sur l’entité et l’évaluation',
					'Créer l’entité, le représentant et l’évaluation.'
				],
				[
					'Affectation',
					'Auteur / Reviewer',
					'Accès à l’audit lié et aux affectations',
					'Affecter les exigences et passer l’évaluation à In progress.'
				],
				[
					'Réponse',
					'Représentant',
					'Compte actif et rôle tiers',
					'Répondre, commenter, joindre des preuves et soumettre.'
				],
				[
					'Revue',
					'Reviewer',
					'Rôle autorisé sur le domaine',
					'Revoir les réponses, les clôturer ou demander des changements.'
				],
				[
					'Approbation finale',
					'Approbateur désigné',
					'Rôle Approbateur sur le domaine',
					'Traiter la demande formelle de validation lorsqu’elle existe.'
				]
			],
			note: 'Le représentant ne doit voir que ses questionnaires, réponses et preuves. Son compte, son rôle, son affectation et le statut de l’audit doivent être cohérents.'
		},
		contract: {
			title: '6. Faire valider un contrat',
			steps: [
				['Rédiger', 'Créer ou modifier le contrat dans son domaine.'],
				['Demander', 'Ouvrir Request validation depuis la page de détail.'],
				['Décider', 'L’approbateur désigné accepte, rejette ou demande une correction.'],
				['Tracer', 'La demande et tous ses événements restent accessibles dans Validation flows.']
			],
			note: 'Le même principe s’applique aux évaluations de risques, BIA, études CRQ et EBIOS RM, suivis des constats, preuves, exceptions, politiques, traitements et accréditations.'
		},
		diagnostics: {
			title: '7. Diagnostic rapide',
			headers: ['Symptôme', 'Contrôles à effectuer'],
			items: [
				[
					'Un utilisateur ne voit aucun objet',
					'Vérifier son groupe ou son affectation de rôle, le domaine couvert et la récursivité.'
				],
				[
					'Le bouton de validation est absent',
					'Vérifier la permission, le statut de l’objet et l’approbateur désigné.'
				],
				[
					'Un tiers ne voit pas un questionnaire',
					'Vérifier le représentant, le compte actif, l’affectation et le statut de l’audit.'
				],
				[
					'Un périmètre n’est pas proposé',
					'Vérifier son appartenance au domaine sélectionné et le droit de lecture sur ce domaine.'
				],
				[
					'Une réponse ne peut plus être modifiée',
					'Vérifier si l’affectation est soumise ou clôturée, ou si l’objet est verrouillé.'
				]
			],
			checklistTitle: 'Avant de lancer une tâche',
			checklist: [
				'Le domaine et le périmètre sont corrects.',
				'Chaque intervenant possède le rôle adapté sur ce domaine.',
				'Les auteurs, reviewers, répondants et approbateurs sont explicitement sélectionnés.',
				'Le statut actuel permet l’action attendue.'
			],
			leastPrivilegeTitle: 'Principe de moindre privilège',
			leastPrivilege:
				'Attribuez les rôles au niveau le plus précis possible. Activez la récursivité uniquement lorsque l’accès à tous les sous-domaines est réellement requis et révisez régulièrement les affectations.'
		}
	}
} as const;

export const documentationRoleCodes = shared.roleCodes;
