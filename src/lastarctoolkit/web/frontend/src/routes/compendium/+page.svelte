<script lang="ts">
	import CompendiumPage from '#lib/compendium/CompendiumPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<CompendiumPage initialData={data} />
