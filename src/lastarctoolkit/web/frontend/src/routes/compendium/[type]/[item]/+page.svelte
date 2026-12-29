<script lang="ts">
	import CompendiumItemPage from '#lib/compendium/item/CompendiumItemPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<CompendiumItemPage
	rawType={data.rawType}
	rawIdentifier={data.rawIdentifier}
	detail={data.detail}
	notFound={data.notFound}
	errorMessage={data.errorMessage}
/>
