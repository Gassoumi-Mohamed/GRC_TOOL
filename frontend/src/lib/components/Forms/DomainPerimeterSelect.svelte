<script lang="ts">
	import { onMount } from 'svelte';
	import { get } from 'svelte/store';
	import type { SuperForm } from 'sveltekit-superforms';
	import * as m from '$paraglide/messages';
	import type { CacheLock } from '$lib/utils/types';
	import {
		perimeterBelongsToFolder,
		relatedObjectId,
		shouldClearPerimeter
	} from '$lib/utils/risk-assessment-perimeter';
	import AutocompleteSelect from './AutocompleteSelect.svelte';
	import FolderTreeSelect from './FolderTreeSelect.svelte';

	type SubmitGuard = () => Promise<boolean>;

	interface Props {
		form: SuperForm<any>;
		folderField?: string;
		perimeterField?: string;
		folderLabel?: string;
		folderHelpText?: string;
		folderContentTypes?: string[];
		perimeterLabel?: string;
		multiple?: boolean;
		nullable?: boolean;
		perimeterDisabled?: boolean;
		cacheLocks?: Record<string, CacheLock>;
		formDataCache?: Record<string, any>;
		initialData?: Record<string, any>;
		object?: Record<string, any>;
		registerSubmitGuard?: (guard?: SubmitGuard) => void;
	}

	let {
		form,
		folderField = 'folder',
		perimeterField = 'perimeter',
		folderLabel = m.folder(),
		folderHelpText = undefined,
		folderContentTypes = ['DO', 'GL'],
		perimeterLabel = m.perimeter(),
		multiple = false,
		nullable = false,
		perimeterDisabled = false,
		cacheLocks = {},
		formDataCache = $bindable({}),
		initialData = {},
		object = {},
		registerSubmitGuard = () => {}
	}: Props = $props();

	let selectedFolder = $state(
		relatedObjectId(get(form.form)[folderField] ?? initialData[folderField] ?? object[folderField])
	);
	const perimeterFolderCache = new Map<string, string>();

	function updatePerimeterError(message?: string) {
		form.errors.update((currentErrors: Record<string, any>) => {
			const nextErrors = { ...currentErrors };
			if (message) nextErrors[perimeterField] = [message];
			else delete nextErrors[perimeterField];
			return nextErrors;
		});
	}

	function selectedPerimeterIds(value: unknown): string[] {
		const values = Array.isArray(value) ? value : [value];
		return values.map(relatedObjectId).filter((id): id is string => Boolean(id));
	}

	function clearPerimeter() {
		form.form.update((currentData) => ({
			...currentData,
			[perimeterField]: multiple ? [] : null
		}));
		formDataCache[perimeterField] = undefined;
	}

	function handleFolderChange(folderValue: unknown) {
		const nextFolder = relatedObjectId(folderValue);
		const currentPerimeter = get(form.form)[perimeterField];

		if (shouldClearPerimeter(selectedFolder, nextFolder, currentPerimeter)) {
			clearPerimeter();
		}

		selectedFolder = nextFolder;
		updatePerimeterError();
	}

	async function perimeterFolderId(perimeterId: string): Promise<string | undefined> {
		const cachedFolder = perimeterFolderCache.get(perimeterId);
		if (cachedFolder) return cachedFolder;

		const response = await fetch(`/perimeters/${perimeterId}`);
		if (!response.ok) throw new Error(`HTTP ${response.status}`);

		const perimeter = await response.json();
		const folderId = relatedObjectId(perimeter.folder);
		if (folderId) perimeterFolderCache.set(perimeterId, folderId);
		return folderId;
	}

	async function validatePerimeterSelection(perimeterValue?: unknown): Promise<boolean> {
		const currentValue = perimeterValue ?? get(form.form)[perimeterField];
		const perimeterIds = selectedPerimeterIds(currentValue);
		const folderId = selectedFolder;

		if (perimeterIds.length === 0) {
			updatePerimeterError();
			return true;
		}

		if (!folderId) {
			updatePerimeterError(m.riskAssessmentPerimeterDomainMismatch());
			return false;
		}

		try {
			const folderIds = await Promise.all(perimeterIds.map(perimeterFolderId));
			const currentFolderId = relatedObjectId(get(form.form)[folderField]);
			const currentPerimeterIds = selectedPerimeterIds(get(form.form)[perimeterField]);

			// Ignore a stale asynchronous result if the user changed the selection meanwhile.
			if (
				currentFolderId !== folderId ||
				currentPerimeterIds.join('|') !== perimeterIds.join('|')
			) {
				return true;
			}

			if (folderIds.some((perimeterFolder) => perimeterFolder !== folderId)) {
				clearPerimeter();
				updatePerimeterError(m.riskAssessmentPerimeterDomainMismatch());
				return false;
			}
		} catch (error) {
			console.error('Error validating perimeter domain:', error);
			updatePerimeterError(m.riskAssessmentPerimeterDomainMismatch());
			return false;
		}

		updatePerimeterError();
		return true;
	}

	onMount(() => {
		const unsubscribe = form.form.subscribe((data) => {
			const nextFolder = relatedObjectId(data[folderField]);
			if (nextFolder !== selectedFolder) handleFolderChange(nextFolder);
		});

		registerSubmitGuard(validatePerimeterSelection);
		return () => {
			unsubscribe();
			registerSubmitGuard(undefined);
		};
	});
</script>

<FolderTreeSelect
	{form}
	field={folderField}
	cacheLock={cacheLocks[folderField]}
	bind:cachedValue={formDataCache[folderField]}
	label={folderLabel}
	helpText={folderHelpText}
	contentTypes={folderContentTypes}
	onChange={handleFolderChange}
	mount={handleFolderChange}
/>
{#key selectedFolder}
	<AutocompleteSelect
		{form}
		{multiple}
		{nullable}
		optionsEndpoint={selectedFolder ? 'perimeters' : ''}
		optionsDetailedUrlParameters={selectedFolder ? [['folder', selectedFolder]] : []}
		optionsFilter={(perimeter) => perimeterBelongsToFolder(perimeter, selectedFolder)}
		optionsExtraFields={[['folder', 'str']]}
		field={perimeterField}
		disabled={perimeterDisabled || !selectedFolder}
		cacheLock={cacheLocks[perimeterField]}
		bind:cachedValue={formDataCache[perimeterField]}
		label={perimeterLabel}
		onChange={validatePerimeterSelection}
		mount={validatePerimeterSelection}
	/>
{/key}
